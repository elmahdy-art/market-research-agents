"""One full run: the real agents, flow, server and check, with the scripted model and the invented pages of the demo."""
import json

from market_agents import demo


def test_the_demo_from_brief_to_plan(tmp_path):
    flow, record, requests = demo.run(tmp_path)

    # Every request is one that Claude Sonnet 5.5 would accept, and carries the amount of thinking.
    assert len(requests) == 9 and all(r["output_config"] == {"effort": "medium"} for r in requests)
    assert not any(name in r for r in requests for name in ("temperature", "top_p", "top_k"))

    # The researcher found links with the real tools, and made one up.
    receipts = [json.loads(line) for line in (tmp_path / "receipts.jsonl").read_text(encoding="utf-8").splitlines()]
    assert {r["tool"] for r in receipts} == {"search", "page"}
    numbers = json.loads((tmp_path / "checks.json").read_text(encoding="utf-8"))
    assert (numbers["answered"], numbers["questions"], numbers["rounds"]) == (5, 5, 2)
    assert (numbers["trusted"], numbers["findings"]) == (5, 6) and numbers["made_up_links"] == [demo.MADE_UP]

    # The false claim and its link are gone before the analyst reads the research.
    for later in ("03-checked-research.md", "04-analysis.md", "05-strategy.md"):
        text = (tmp_path / later).read_text(encoding="utf-8")
        assert demo.MADE_UP not in text and "ten years" not in text

    # The model's verdict on itself is replaced by the measured one.
    plan = (tmp_path / "06-launch-plan.md").read_text(encoding="utf-8")
    assert "Every check has passed" not in plan and plan.count("## 15.") == 1
    assert "5 of 6 (83.3%) | met" in plan and "| 0 | 1 | missed |" in plan

    # What it cost is counted for every step.
    assert [s["step"] for s in record["steps"]][-1] == "the launch plan" and all(s["in"] and s["out"] for s in record["steps"])
    assert record["tokens_in"] == sum(s["in"] for s in record["steps"]) and "dollars" not in record
