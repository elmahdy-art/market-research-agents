"""The whole system without keys, costs or internet: uv run demo

The agents, the search server, the flow and the check are the real ones. Only the model's answers are scripted and
the web is seven invented pages. In the script the researcher makes up a link, and the planner writes at the end
that every check has passed. You can watch what the code does about both.
"""
import argparse
import json
import os
import shutil
import time
from pathlib import Path

from .brief import Brief
from .prompts import ROLES
from .settings import Settings

BRIEF = Brief(
    product="An app that takes bookings and payments for climbing gyms",
    market="Booking software for climbing gyms",
    region="Portugal",
    buyers="Owners of climbing gyms with one or two halls",
    competitors=[{"name": "Belaybook", "site": "belaybook.example"}, {"name": "Chalkline", "site": "chalkline.example"}],
    public_bodies=["sportoffice.example"],
)

COUNT = "https://www.sportoffice.example/reports/climbing-2026"
WAIVERS = "https://www.sportoffice.example/guides/waivers"
BELAY_PRICES = "https://belaybook.example/pricing"
BELAY_STORY = "https://belaybook.example/stories/two-halls"
CHALK_PRICES = "https://chalkline.example/plans"
FORUM = "https://www.climbingclub.example/forum/software"
MADE_UP = "https://www.climbing-law-review.example/waivers-2026"

PAGES = {
    COUNT: ("Climbing gyms in Portugal, 2026",
            "The office counted 84 climbing gyms in 2026, up from 61 in 2023. Two out of three have a single hall."),
    WAIVERS: ("How to keep signed waivers",
              "A gym keeps a signed waiver for three years, and deletes it within 30 days when the climber asks."),
    BELAY_PRICES: ("Belaybook pricing", "Starter is 39 euros per month for one hall. Team is 89 euros per month for three halls."),
    BELAY_STORY: ("Two halls, one calendar",
                  "Before Belaybook, the front desk of this gym typed its phone bookings into a spreadsheet every evening."),
    CHALK_PRICES: ("Chalkline plans and pricing", "There is one plan. It is 55 euros per month and has every feature."),
    FORUM: ("Which software do you use?",
            "Most gym owners ask each other at the spring meeting of their association before they buy software."),
    "https://gymowners.example/blog/empty-places": ("Empty places on weekday evenings",
                                                    "One booked place in seven stays empty in our gym on weekday evenings."),
}


# What a run writes. The demo starts with an empty folder, so it may clear these, and nothing else.
RUN_FILES = {"01-questions.md", "02-research.md", "02-research-second-look.md", "03-checked-research.md", "04-analysis.md",
             "05-strategy.md", "06-launch-plan.md", "checks.json", "findings.json", "receipts.jsonl", "run.json"}


def as_list(items):
    return f"```json\n{json.dumps(items, indent=1)}\n```"


QUESTIONS = """# Research plan

| | Question | Why it matters |
|---|---|---|
| Q01 | How many climbing gyms are there in Portugal, and is the number growing? | the size of the market |
| Q02 | What bothers the owners about bookings today? | the reason to buy |
| Q03 | What do Belaybook and Chalkline charge? | our own price |
| Q04 | Which rules apply to the waivers that climbers sign? | what the app has to do |
| Q05 | How do owners hear about new software? | how to reach them |

""" + as_list([{"question": f"Q{i:02d}", "text": text} for i, text in enumerate((
    "How many climbing gyms are there in Portugal, and is the number growing?", "What bothers the owners about bookings today?",
    "What do Belaybook and Chalkline charge?", "Which rules apply to the waivers that climbers sign?",
    "How do owners hear about new software?"), 1)])

FIRST_LOOK = f"""The market is small and growing. There were 84 climbing gyms in 2026 (Q01-1).
Phone bookings still end up in a spreadsheet at some gyms (Q02-1).
Belaybook starts at 39 euros a month (Q03-1) and Chalkline has one plan at 55 (Q03-2).
Waivers have to be kept for ten years (Q04-1), see {MADE_UP}.
I found nothing about how owners hear about software, so Q05 is open.

""" + as_list([
    {"id": "Q01-1", "question": "Q01", "claim": "Portugal had 84 climbing gyms in 2026, up from 61 in 2023", "link": COUNT},
    {"id": "Q02-1", "question": "Q02", "claim": "A gym typed its phone bookings into a spreadsheet every evening", "link": BELAY_STORY},
    {"id": "Q03-1", "question": "Q03", "claim": "Belaybook costs 39 euros a month for one hall and 89 for three", "link": BELAY_PRICES},
    {"id": "Q03-2", "question": "Q03", "claim": "Chalkline has one plan at 55 euros a month", "link": CHALK_PRICES},
    {"id": "Q04-1", "question": "Q04", "claim": "Waivers have to be kept for ten years", "link": MADE_UP},
])

SECOND_LOOK = """A gym keeps a waiver for three years and deletes it within 30 days on request (Q04-1).
Owners ask each other at the spring meeting of their association before they buy (Q05-1).

""" + as_list([
    {"id": "Q04-1", "question": "Q04", "claim": "Waivers are kept for three years and deleted within 30 days on request", "link": WAIVERS},
    {"id": "Q05-1", "question": "Q05", "claim": "Most owners ask each other at the association's spring meeting", "link": FORUM},
])

ANALYSIS = """| | Belaybook | Chalkline |
|---|---|---|
| Price a month | 39 euros for one hall, 89 for three (Q03-1) | 55 euros, one plan (Q03-2) |

Two out of three gyms have a single hall (Q01-1), so Belaybook's 39 euros is the price to compare with.
Nobody we found talks about waivers, although the rule for them is strict (Q04-1). That looks like an opening."""

STRATEGY = """- ADVICE: start with gyms that have one hall. They are two thirds of the market (Q01-1).
- FACT: owners ask each other at the spring meeting before they buy (Q05-1).
- ADVICE: go to that meeting with three gyms that already use the app.
- ADVICE: lead with waivers that delete themselves in time, because the rule gives 30 days (Q04-1).
- ASSUMPTION: a gym with one hall will not pay more than Belaybook's 39 euros (Q03-1)."""

PLAN = f"""# Launch plan: a booking app for climbing gyms in Portugal

Start with gyms that have one hall, win three of them before the spring meeting, and lead with waivers. The prices of both
competitors are known. How many gyms would switch is not.

## 1. The brief
An app that takes bookings and payments, for owners of gyms with one or two halls.

## 3. The market
Portugal had 84 climbing gyms in 2026, up from 61 in 2023 (Q01-1).

## 6. Prices
| Competitor | Price |
|---|---|
| Belaybook | 39 euros a month for one hall, 89 for three (Q03-1) |
| Chalkline | 55 euros a month (Q03-2) |

## 11. The first 90 days
| Days | Action | Owner | Result |
|---|---|---|---|
| 1 to 30 | Build the waiver reminder | Product | It deletes a waiver within 30 days (Q04-1) |
| 31 to 60 | Bring three gyms on board | Sales | Three gyms take all their bookings with it |
| 61 to 90 | Show it at the spring meeting (Q05-1) | Founder | Ten gyms ask for a trial |

## 14. Sources
| Id | What it says | Link |
|---|---|---|
| Q01-1 | 84 climbing gyms in 2026 | {COUNT} |
| Q03-1 | Belaybook's prices | {BELAY_PRICES} |
| Q03-2 | Chalkline's price | {CHALK_PRICES} |
| Q04-1 | The rule for waivers | {WAIVERS} |
| Q05-1 | How owners choose | {FORUM} |

## 15. Quality report
All five questions were answered at the first attempt, and every link was checked. There are no made up links.
Every check has passed."""


def script(told, turn):
    """What the pretend Claude says. A list means tool calls, a text means that it is done."""
    role = next(name for name, words in ROLES.items() if words["role"] in told)
    if role == "planner":
        return PLAN if "Put the finished launch plan together" in told else QUESTIONS
    if role == "analyst":
        return ANALYSIS
    if role == "strategist":
        return STRATEGY
    names = [c.name for c in BRIEF.competitors]
    if "This is a second look" in told:
        return SECOND_LOOK if turn else [("search_web", {"words": "how long to keep signed waivers"}),
                                         ("search_web", {"words": "which software gym owners choose"})]
    if turn == 0:
        return [("search_trusted", {"words": "climbing gyms in Portugal"}),
                ("search_trusted", {"words": "front desk phone bookings"}),
                ("find_prices", {"competitors": names, "category": "booking software"})]
    if turn == 1:
        return [("read_page", {"link": BELAY_PRICES}), ("read_page", {"link": CHALK_PRICES})]
    return FIRST_LOOK


def run(folder):
    """One run on the pretend web. Gives back the flow, the record of the run and what the pretend Claude was asked."""
    from .cli import run as real_run
    from .pretend import PretendWeb, pretend_claude

    web = PretendWeb(PAGES, folder / "receipts.jsonl", BRIEF.official_sites)
    before = {name: os.environ.get(name) for name in ("ANTHROPIC_BASE_URL", "ANTHROPIC_API_KEY")}
    with pretend_claude(script) as (address, requests):
        os.environ.update(ANTHROPIC_BASE_URL=address, ANTHROPIC_API_KEY="demo")
        try:
            flow, record = real_run(BRIEF, Settings(model="pretend-claude"), folder, web=web)
        finally:
            for name, value in before.items():
                os.environ.pop(name, None) if value is None else os.environ.update({name: value})
    return flow, record, requests


def serve_for_n8n(folder, search_port=8000, claude_port=8792):
    """The pretend web and the pretend Claude for the n8n version, until you stop them."""
    from .pretend import PretendWeb, pretend_claude
    from .server import running

    web = PretendWeb(PAGES, folder / "receipts.jsonl", BRIEF.official_sites)
    with pretend_claude(script, claude_port) as (claude, _), running(web, "demo", search_port) as search:
        print(f"Pretend search server: {search}\nPretend Claude:        {claude}\nStop them with Ctrl+C.", flush=True)
        try:
            while True:
                time.sleep(1)
        except KeyboardInterrupt:
            pass


def main():
    parser = argparse.ArgumentParser(description="Run the whole system without keys, costs or internet.")
    parser.add_argument("--out", default="output/demo", help="folder for the results")
    parser.add_argument("--n8n", action="store_true", help="only start the pretend servers, for the n8n version")
    args = parser.parse_args()
    folder = Path(args.out)
    if args.n8n:
        return serve_for_n8n(folder)
    strange = sorted(f.name for f in folder.iterdir() if f.name not in RUN_FILES) if folder.exists() else []
    if strange:
        raise SystemExit(f"{folder} also holds {', '.join(strange[:3])}. Choose another folder with --out.")
    shutil.rmtree(folder, ignore_errors=True)

    print("A demo with invented pages and a scripted model. The agents, the flow and the check are the real ones.\n")
    flow, _, _ = run(folder)
    print("\nThe pretend model ended its plan with \"Every check has passed.\" Code took that out and wrote this:\n")
    print(flow.state.plan.split("## 15. ")[1])
    print(f"The whole plan is {folder / '06-launch-plan.md'}")
