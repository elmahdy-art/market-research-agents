"""The commands: research, chat, server and check-links. The demo has a file of its own."""
import argparse
import json
import secrets
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import requests

from .brief import Brief, competitors_from
from .settings import Settings, read

EXAMPLE = "briefs/support-assistant-india.json"

# Dollars per million tokens, in and out. Anthropic's list prices in December 2026.
PRICES = {"claude-sonnet-5-5": (2, 10), "claude-opus-5-5": (4, 20)}


def run(brief, settings, folder, web=None, loud=False):
    """One full run. Starts the search server, lets the agents work, and writes everything into the folder."""
    from .flow import LaunchPlanFlow        # CrewAI takes seconds to load, so only when it is needed
    from .server import running
    from .team import Team, build_model
    from .web import Web

    web = web or Web(settings.serpapi_key, folder / "receipts.jsonl", brief.official_sites)
    key = secrets.token_urlsafe(24)
    with running(web, key) as address:
        team = Team(build_model(settings), address, key, loud)
        flow = LaunchPlanFlow(brief=brief, team=team, links=web.links, folder=folder, suppress_flow_events=not loud)
        flow.kickoff()

    tokens_in, tokens_out = (sum(t[way] for t in team.tokens) for way in ("in", "out"))
    record = {"model": team.model.model, "effort": settings.effort if settings.provider == "claude" else None,
              "seconds": flow.seconds, "tokens_in": tokens_in, "tokens_out": tokens_out, "steps": team.tokens}
    if team.model.model in PRICES:
        price_in, price_out = PRICES[team.model.model]
        record["dollars"] = round((tokens_in * price_in + tokens_out * price_out) / 1e6, 2)
    (folder / "run.json").write_text(json.dumps(record, indent=1), encoding="utf-8")
    return flow, record


def ready():
    """The settings, if the keys that a run needs are there."""
    settings = Settings.load()
    missing = [name for name, needed in (("SERPAPI_API_KEY", True), ("ANTHROPIC_API_KEY", settings.provider == "claude"))
               if needed and not read(name)]
    if missing:
        raise SystemExit(f"Please set {' and '.join(missing)} in .env first. To look around without any key: uv run demo")
    return settings


def start(settings, brief, args):
    if settings.provider == "claude" and not args.yes:
        print(f"This run uses {settings.model} and your SerpAPI searches. With Claude Sonnet 5.5, earlier runs cost\n"
              "$1.04 to $1.32 each and used 34 to 58 searches.")
        if input("Go ahead? [y/N] ").strip().lower() not in ("y", "yes"):
            raise SystemExit("Nothing was started.")
    folder = Path(args.out or f"output/{time.strftime('%Y-%m-%d-%H%M')}")
    if (folder / "receipts.jsonl").exists():
        raise SystemExit(f"{folder} already holds a run. Choose another folder with --out.")
    flow, record = run(brief, settings, folder, loud=args.loud)
    cost = f", about ${record['dollars']:.2f}" if "dollars" in record else ""
    print(f"\nDone in {flow.seconds / 60:.1f} minutes{cost}. The plan is {folder / '06-launch-plan.md'}")


def options(description):
    parser = argparse.ArgumentParser(description=description)
    parser.add_argument("--out", help="folder for the results (output/ and the time, unless you say otherwise)")
    parser.add_argument("--yes", action="store_true", help="don't ask before spending money")
    parser.add_argument("--loud", action="store_true", help="show everything the agents say and do")
    return parser


def research():
    parser = options("Research a market and write the launch plan.")
    parser.add_argument("brief", nargs="?", default=EXAMPLE, help=f"a brief as a JSON file ({EXAMPLE})")
    args = parser.parse_args()
    start(ready(), Brief.load(args.brief), args)


def chat():
    """Asks for the brief in the terminal."""
    args = options("Answer a few questions and get a launch plan.").parse_args()
    settings = ready()
    print("Tell me about the launch.\n")
    start(settings, ask_for_brief(), args)


def ask_for_brief(ask=input):
    def answer(question, needed=True):
        while not (text := ask(question).strip()) and needed:
            print("I need an answer to this one.")
        return text

    return Brief(
        product=answer("What is the product? "),
        market=answer("Which market is it in? "),
        region=answer("Which country or region? "),
        buyers=answer("Who buys it? "),
        competitors=competitors_from(answer("Competitors and their sites (Zendesk zendesk.com, Intercom intercom.com): ")),
        public_bodies=answer("Regulators or public bodies to trust, such as rbi.org.in (or just Enter): ", needed=False).split(","),
    )


def server():
    """Only the search server, for n8n."""
    import uvicorn

    from .server import build_app
    from .web import Web

    parser = argparse.ArgumentParser(description="Run the search server on its own, for n8n.")
    parser.add_argument("brief", nargs="?", default=EXAMPLE, help="the brief, for the list of official sites")
    parser.add_argument("--out", default=f"output/n8n-{time.strftime('%Y-%m-%d-%H%M')}", help="folder for the receipts")
    args = parser.parse_args()
    settings = Settings.load()
    if not settings.serpapi_key or not settings.server_key:
        raise SystemExit("Please set SERPAPI_API_KEY and SEARCH_SERVER_KEY in .env first.")
    receipts = Path(args.out) / "receipts.jsonl"
    web = Web(settings.serpapi_key, receipts, Brief.load(args.brief).official_sites)
    print(f"The search server is at http://{settings.server_host}:{settings.server_port}/mcp\n"
          f"It writes its receipts to {receipts}. Stop it with Ctrl+C.")
    uvicorn.run(build_app(web, settings.server_key, settings.server_host), host=settings.server_host,
                port=settings.server_port, log_level="warning")


def check_links():
    """Opens every link of a finished run. Links can be real and still not open."""
    parser = argparse.ArgumentParser(description="Open every link of a finished run and list the ones that fail.")
    parser.add_argument("folder", help="the folder of the run, such as output/2026-12-25-1430")
    findings = json.loads((Path(parser.parse_args().folder) / "findings.json").read_text(encoding="utf-8"))["kept"]
    links = sorted({f["link"] for f in findings})
    with ThreadPoolExecutor(max_workers=10) as pool:
        answers = dict(zip(links, pool.map(trouble, links)))
    failed = {link: why for link, why in answers.items() if why}
    print(f"{len(links) - len(failed)} of {len(links)} links open.")
    for link, why in failed.items():
        print(f"  {why:12s} {link}")


def trouble(link):
    """What went wrong with a link, or nothing. Sites that turn programs away (401, 403, 429) are not broken."""
    try:
        with requests.get(link, headers={"User-Agent": "Mozilla/5.0"}, timeout=10, stream=True) as answer:
            code = answer.status_code
    except requests.RequestException:
        return "no answer"
    return f"error {code}" if code >= 400 and code not in (401, 403, 429) else ""
