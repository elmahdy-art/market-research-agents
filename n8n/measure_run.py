"""Reads a finished run out of n8n and writes the same files that the CrewAI version writes.

    uv run n8n/measure_run.py                    the newest run
    uv run n8n/measure_run.py --run 5            a certain one
    uv run n8n/measure_run.py --out output/x     into a folder of your choice

n8n keeps its runs in a database in your user folder. This script reads a copy, so it changes nothing there
and also works while n8n is running.
"""
import argparse
import json
import os
import shutil
import sqlite3
import tempfile
from pathlib import Path

from market_agents.cli import PRICES

WORKFLOW = "marketResearchAgents"
STEPS = {"Claude, planner": "the research questions", "Claude, researcher": "the findings, each with its link",
         "Claude, second look": "the findings, each with its link", "Claude, analyst": "the analysis",
         "Claude, strategist": "the strategy", "Claude, the plan": "the launch plan"}


def unfold(text):
    """n8n stores a run as one flat list. Inside it, a text is not a text but the place of the real value."""
    flat, done = json.loads(text), {}

    def value(place):
        if place in done:
            return done[place]
        thing = flat[place]
        if isinstance(thing, list):
            done[place] = result = []
            result.extend(value(int(x)) if isinstance(x, str) else x for x in thing)
        elif isinstance(thing, dict):
            done[place] = result = {}
            result.update((k, value(int(x)) if isinstance(x, str) else x) for k, x in thing.items())
        else:
            result = thing
        return result

    return value(0)


def load(database, run=None):
    if not database.exists():
        raise SystemExit(f"There is no n8n database at {database}. Has n8n run on this computer yet?")
    with tempfile.TemporaryDirectory() as folder:
        for file in database.parent.glob(database.name + "*"):       # the newest runs may still be in the -wal file
            shutil.copy2(file, folder)
        db = sqlite3.connect(Path(folder) / database.name)
        try:
            if run is None:
                run = db.execute("select max(id) from execution_entity where workflowId = ?", (WORKFLOW,)).fetchone()[0]
            row = db.execute("select e.status, d.data from execution_entity e join execution_data d on d.executionId = e.id "
                             "where e.id = ?", (run,)).fetchone()
        finally:
            db.close()
    if not row:
        raise SystemExit(f"There is no run{f' {run}' if run else ''} of the workflow in {database}")
    return run, row[0], unfold(row[1])["resultData"]


def output_of(nodes, name):
    """What a node handed on, or nothing if it did not run."""
    try:
        return nodes[name][-1]["data"]["main"][0][0]["json"]
    except (KeyError, IndexError, TypeError):
        return {}


def tokens(nodes):
    """n8n keeps the exact count of a call, or its own estimate when the answer was streamed."""
    for node, step in STEPS.items():
        for attempt in nodes.get(node, []):
            for group in (attempt.get("data") or {}).get("ai_languageModel") or []:
                for item in group or []:
                    exact = item["json"].get("tokenUsage")
                    count = exact or item["json"].get("tokenUsageEstimate")
                    if count:
                        yield {"step": step, "in": count.get("promptTokens", 0), "out": count.get("completionTokens", 0),
                               "estimated": not exact}


def main():
    home = Path(os.environ.get("N8N_USER_FOLDER") or Path.home())
    parser = argparse.ArgumentParser(description="Read a finished run out of n8n.")
    parser.add_argument("--run", type=int, help="its number in n8n (the newest one)")
    parser.add_argument("--out", help="folder for the files (output/n8n-run- and the number)")
    parser.add_argument("--database", type=Path, default=home / ".n8n" / "database.sqlite")
    args = parser.parse_args()

    run, status, result = load(args.database, args.run)
    nodes = result["runData"]
    folder = Path(args.out or f"output/n8n-run-{run}")
    first, second = output_of(nodes, "Check"), output_of(nodes, "Check the second look")
    checked, plan = second or first, output_of(nodes, "Add what code measured")
    numbers = plan.get("numbers") or checked.get("numbers", {})
    files = {
        "01-questions.md": output_of(nodes, "Planner").get("text"),
        "02-research.md": output_of(nodes, "Researcher").get("output"),
        "02-research-second-look.md": output_of(nodes, "Researcher, second look").get("output"),
        "03-checked-research.md": checked.get("checked_research"),
        "04-analysis.md": output_of(nodes, "Analyst").get("text"),
        "05-strategy.md": output_of(nodes, "Strategist").get("text"),
        "06-launch-plan.md": plan.get("plan"),
        "checks.json": json.dumps(numbers, indent=1),
        "findings.json": json.dumps({"kept": checked.get("kept", []), "cut": checked.get("cut", [])}, indent=1, ensure_ascii=False),
    }

    used = list(tokens(nodes))
    settings = next((n["parameters"] for n in result.get("workflowData", {}).get("nodes", []) if n["name"] == "Claude, planner"), {})
    model = settings.get("model", {}).get("value", "claude-sonnet-5-5")
    record = {"model": model, "status": status, "seconds": numbers.get("seconds"),
              "tokens_in": sum(t["in"] for t in used), "tokens_out": sum(t["out"] for t in used), "steps": used,
              "google_doc": output_of(nodes, "Run log").get("google_doc")}
    if any(t["estimated"] for t in used):
        record["note"] = "n8n estimated the tokens from the visible text. Claude's thinking is missing, so the real cost is higher."
    if model in PRICES:
        record["dollars"] = round((record["tokens_in"] * PRICES[model][0] + record["tokens_out"] * PRICES[model][1]) / 1e6, 2)
    files["run.json"] = json.dumps(record, indent=1)

    folder.mkdir(parents=True, exist_ok=True)
    for name, text in files.items():
        if text:
            (folder / name).write_text(text, encoding="utf-8")
    print(f"Run {run} ({status}) is in {folder}")
    print(json.dumps(numbers, indent=1))
    if result.get("error"):
        print("It stopped with an error:", result["error"].get("message"))


if __name__ == "__main__":
    main()
