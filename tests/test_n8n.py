"""The n8n version. Its words and its code are the current ones, and its check marks research exactly as evidence.py does."""
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

from market_agents import evidence, report
from market_agents.brief import Brief
from market_agents.cli import EXAMPLE

N8N = Path(__file__).resolve().parents[1] / "n8n"
sys.path.insert(0, str(N8N))
import sync  # noqa: E402

WORKFLOW = json.loads((N8N / "workflow.json").read_text(encoding="utf-8"))
NODES = {node["name"]: node for node in WORKFLOW["nodes"]}
needs_node = pytest.mark.skipif(not shutil.which("node"), reason="Node is not installed")

# Runs the code of some nodes one after the other, the way n8n would, and prints what each one hands on.
RUNNER = """
const { steps, known } = JSON.parse(require('fs').readFileSync(0, 'utf8'));
const node = (name) => { if (!known[name]) throw new Error('No output of ' + name); return { first: () => ({ json: known[name] }) }; };
for (const { name, code, input } of steps) {
  const json = input ?? {};
  known[name] = new Function('$input', '$', '$json', '$execution', code)({ first: () => ({ json }) }, node, json, { id: '1' })[0].json;
}
console.log(JSON.stringify(known));
"""


def in_n8n(known, *steps):
    steps = [{"name": name, "code": NODES[name]["parameters"]["jsCode"], "input": given} for name, given in steps]
    done = subprocess.run(["node", "-e", RUNNER], input=json.dumps({"steps": steps, "known": known}), capture_output=True,
                          text=True, encoding="utf-8", timeout=30)
    assert done.returncode == 0, done.stderr
    return json.loads(done.stdout)


def test_the_workflow_has_the_current_words_and_code():
    text = (N8N / "workflow.json").read_text(encoding="utf-8")
    assert sync.as_file(sync.synced(json.loads(text))) == text, "run: uv run n8n/sync.py"


def test_every_node_that_is_named_exists():
    named = set(re.findall(r"\$\('([^']+)'\)", json.dumps(WORKFLOW)))
    linked = {end["node"] for ways in WORKFLOW["connections"].values() for outs in ways.values() for out in outs for end in out}
    assert named | linked | set(WORKFLOW["connections"]) <= set(NODES)


def test_no_key_and_nobodys_account_is_in_the_files():
    credentials = json.loads((N8N / "credentials.json").read_text(encoding="utf-8"))
    assert all(value.startswith("={{ $env.") for c in credentials for value in c["data"].values())
    used = {(c["id"], c["name"]) for node in WORKFLOW["nodes"] for c in node.get("credentials", {}).values()}
    assert used == {(c["id"], c["name"]) for c in credentials}


# Research with everything in it that has gone wrong before: look-alike dashes, capitals, made up links, neighbours
# with similar names, a second round that starts counting at 1 again.
LINKS = [{"link": f"https://good.example/{i}", "rating": "official"} for i in range(1, 14)] + \
        [{"link": f"https://blog.example/{i}", "rating": "other"} for i in range(1, 4)]
LINKS[1]["rating"] = "known"


def one(name, link, question=None):
    return {"id": name, "question": question or name.split("-")[0], "claim": f"claim of {name}, 5\u00a0% \u00fcber alles", "link": link}


def as_answer(text, findings):
    return f"{text}\n```json\n{json.dumps(findings, ensure_ascii=False)}\n```"


MESSY_FIRST = as_answer(
    "Good (Q01-1) and https://good.example/1.\nBad (Q02\u20111).\nSee [this](https://made-up.example/a).\n"
    "Fine, a longer one: https://made-up.example/a-real-page\nAlso fine (Q02-10).\n\n| Q01-2 | x |",
    [one("Q01-1", "https://GOOD.example/1/"), one("Q01-2", "https://blog.example/1", "Q\u201101"),
     one("Q02-1", "https://made-up.example/a"), one("Q02-1", "https://made-up.example/a"), {"question": "Q03", "claim": "no link"}])
MESSY_SECOND = as_answer("New (Q01-1), and (Q02-1) and (Q03-1).",
                         [one("Q01-1", "https://good.example/2"), one("Q02-1", "https://good.example/3"), one("Q03-1", "https://blog.example/2")])
CASES = {
    "messy": [MESSY_FIRST, MESSY_SECOND],
    "nothing found": ["I found nothing."],
    "two of three answered": [as_answer("Words.", [one("Q01-1", LINKS[0]["link"]), one("Q02-1", LINKS[1]["link"])])],
    "a link only in the text": [as_answer("Real: https://good.example/1.\nNot: [x](https://made-up.example/z), https://made-up.example/a\\_b", [one("Q01-1", LINKS[0]["link"])])],
    "findings without a link": [as_answer("Nothing on that (Q01-1).", [one("Q01-1", None), one("Q02-1", "not found"), one("Q03-1", LINKS[0]["link"])])],
    "a broken list": ["Words (Q01-1).\n```json\n[{\"id\": \"Q01-1\", \n```"],
    "13 of 16, where rounding differs": [as_answer("Words.", [one(f"Q0{i % 3 + 1}-{i}", x["link"]) for i, x in enumerate(LINKS)])],
}


@needs_node
@pytest.mark.parametrize("answers", CASES.values(), ids=CASES)
def test_both_versions_mark_the_same_research_the_same_way(answers):
    plan = as_answer("Plan", [{"question": f"Q0{i}", "text": "?"} for i in (1, 2, 3)])
    review = evidence.Review(evidence.questions_in(plan))
    for answer in answers:
        review.add(answer, {evidence.link_key(x["link"]): x["rating"] for x in LINKS})

    # n8n gets the same links the way its tools hand them over: as text inside lists.
    observed = [{"observation": json.dumps([{"type": "text", "text": json.dumps({"results": LINKS})}])}]
    names = ["Check", "Check the second look"][:len(answers)]
    known = in_n8n({"Planner": {"text": plan}}, *[
        (name, {"output": answer, "intermediateSteps": observed if name == "Check" else []}) for name, answer in zip(names, answers)])
    theirs = known[names[-1]]
    assert theirs["numbers"] == review.numbers()
    assert theirs["checked_research"] == review.as_text()
    assert theirs["summary"] == review.summary()
    assert [f.get("link") for f in theirs["cut"]] == [f.get("link") for f in review.cut]


@needs_node
@pytest.mark.parametrize("plan", [
    "# Plan\n\n## 14. Sources\nrows\n\n## 15. Quality Gate Report\nAll PASS",
    "# Plan\n## 2. Quality check\nGood.\n### More\nReally.\n## 3. The market\nIt grows.\n\n# Quality report\nPASS",
    "# Plan\n## 5. Rivals\nTheir quality report is public.",
    "# Plan\nGood (Q01-1), https://good.example/1.\nBad: https://made-up.example/late\nOdd (Q07\u20112) and (Q01-2b).",
])
def test_both_versions_end_the_plan_the_same_way(plan):
    questions = as_answer("Plan", [{"question": f"Q0{i}", "text": "?"} for i in (1, 2, 3)])
    review = evidence.Review(evidence.questions_in(questions))
    review.add(MESSY_FIRST, {evidence.link_key(x["link"]): x["rating"] for x in LINKS})
    observed = [{"observation": json.dumps({"results": LINKS})}]
    known = in_n8n({"Planner": {"text": questions}, "Brief": {"started": 0, "brief": {"product": "x"}}},
                   ("Check", {"output": MESSY_FIRST, "intermediateSteps": observed}))
    known["Research done"] = known["Check"]
    theirs = in_n8n(known, ("Add what code measured", {"text": plan}))["Add what code measured"]
    checked = review.check_plan(report.without_own_verdict(plan))
    numbers = review.numbers(theirs["numbers"]["seconds"])
    assert theirs["numbers"] == numbers
    assert theirs["plan"] == f"{checked}\n\n{report.checked_section(numbers)}\n"


@needs_node
def test_both_versions_read_the_brief_the_same_way():
    known = in_n8n({}, ("Brief", {}))
    assert known["Brief"]["text"] == Brief.load(EXAMPLE).as_text()
    other = {"product": "A", "market": "B", "region": "C", "buyers": "D", "competitors": [{"name": "E"}, {"name": "F", "site": "f.example"}]}
    assert in_n8n({}, ("Brief", {"body": other}))["Brief"]["text"] == Brief.model_validate(other).as_text()
