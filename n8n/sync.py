"""Puts the prompts and the code into workflow.json, so that n8n and CrewAI always use the same words.

    uv run n8n/sync.py          after a change in prompts.py, in nodes/ or in the example brief

The layout and the settings of the nodes stay as they are in the file. tests/test_n8n.py checks that this was done.
"""
import json
import re
from pathlib import Path

from market_agents import prompts

HERE = Path(__file__).resolve().parent
WORKFLOW = HERE / "workflow.json"


def from_node(node, field):
    """Text that n8n fills in while it runs."""
    return f"{{{{ $('{node}').first().json.{field} }}}}"


BRIEF = from_node("Brief", "text")
QUESTIONS = from_node("Planner", "text")
FINDINGS = from_node("Research done", "checked_research")
ANALYSIS = from_node("Analyst", "text")

TASKS = {       # node: (who, the task)
    "Planner": ("planner", prompts.questions(BRIEF)),
    "Researcher": ("researcher", prompts.research(BRIEF, QUESTIONS)),
    "Researcher, second look": ("researcher", prompts.second_look(prompts.research(BRIEF, QUESTIONS), from_node("Check", "open"))),
    "Analyst": ("analyst", prompts.analysis(FINDINGS)),
    "Strategist": ("strategist", prompts.strategy(BRIEF, FINDINGS, ANALYSIS)),
    "Planner writes the plan": ("planner", prompts.plan(
        BRIEF, QUESTIONS, FINDINGS, ANALYSIS, from_node("Strategist", "text"),
        from_node("Research done", "summary"))),
}


def code(name, **constants):
    text = (HERE / "nodes" / name).read_text(encoding="utf-8")
    for constant, value in constants.items():
        text, found = re.subn(rf"^const {constant} = .*$", lambda _: f"const {constant} = {value};", text, flags=re.M)
        assert found == 1, f"{name} has no line for {constant}"
    return text


def code_nodes():
    example = json.loads((HERE.parent / "briefs" / "support-assistant-india.json").read_text(encoding="utf-8"))
    shared = code("shared.js")
    return {
        "Brief": code("brief.js", EXAMPLE=json.dumps(example, indent=2)),
        "Check": shared + code("check.js"),
        "Check the second look": shared + code("check.js", FIRST_CHECK="'Check'"),
        "Add what code measured": shared + code("finish.js"),
        "Prepare the Google Doc": code("google_doc.js"),
        "Run log": code("run_log.js"),
    }


def synced(workflow):
    nodes = {node["name"]: node["parameters"] for node in workflow["nodes"]}
    for name, (who, task) in TASKS.items():
        words = prompts.ROLES[who]
        system = f"You are {words['role']}. {words['backstory']}\nYour personal goal is: {words['goal']}"
        nodes[name]["text"] = "=" + task
        if "options" in nodes[name] and "systemMessage" in nodes[name]["options"]:      # an agent with tools
            nodes[name]["options"]["systemMessage"] = system
        else:
            nodes[name]["messages"] = {"messageValues": [{"message": system}]}
    for name, text in code_nodes().items():
        nodes[name]["jsCode"] = text
    return workflow


def as_file(workflow):
    return json.dumps(workflow, indent=2, ensure_ascii=False) + "\n"


if __name__ == "__main__":
    WORKFLOW.write_text(as_file(synced(json.loads(WORKFLOW.read_text(encoding="utf-8")))), encoding="utf-8", newline="\n")
    print(f"{WORKFLOW.name} has the current prompts and code.")
