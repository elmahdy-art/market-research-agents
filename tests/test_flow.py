"""The way through the steps, with a team that only pretends to work."""
import json

import pytest

from market_agents.demo import BRIEF
from market_agents.flow import LaunchPlanFlow

LINKS = {"https://real.example/1": "official"}


def findings(*questions, link="https://real.example/1"):
    return "Words.\n```json\n" + json.dumps(
        [{"id": f"{q}-1", "question": q, "claim": "c", "link": link} for q in questions]) + "\n```"


class PretendTeam:
    """Hands out prepared answers and writes down who was asked for what."""

    def __init__(self, *research, plan="# Plan"):
        self.research, self.plan, self.asked = list(research), plan, []

    def ask(self, name, task, answer):
        self.asked.append((name, task))
        if name == "planner" and answer == "the research questions":
            return "```json\n" + json.dumps([{"question": f"Q0{i}", "text": "?"} for i in (1, 2)]) + "\n```"
        return self.research.pop(0) if name == "researcher" else self.plan if name == "planner" else f"words of the {name}"


def go(team, folder):
    flow = LaunchPlanFlow(brief=BRIEF, team=team, links=LINKS, folder=folder, suppress_flow_events=True)
    flow.kickoff()
    return flow, [name for name, _ in team.asked]


def test_enough_answers_go_straight_on(tmp_path):
    _, order = go(PretendTeam(findings("Q01", "Q02")), tmp_path)
    assert order == ["planner", "researcher", "analyst", "strategist", "planner"]


def test_too_few_answers_send_the_researcher_back_once(tmp_path):
    team = PretendTeam(findings("Q01"), findings("Q02"))
    flow, order = go(team, tmp_path)
    assert order == ["planner", "researcher", "researcher", "analyst", "strategist", "planner"]
    assert "a real link: Q02." in team.asked[2][1]
    assert flow.review.open == [] and (tmp_path / "02-research-second-look.md").exists()


def test_a_second_miss_does_not_start_a_third_round(tmp_path):
    flow, order = go(PretendTeam(findings("Q01"), findings("Q01")), tmp_path)
    assert order.count("researcher") == 2 and order[-1] == "planner"
    assert "Still open: Q02." in flow.state.plan


def test_made_up_links_never_reach_the_others(tmp_path):
    team = PretendTeam(findings("Q01", link="https://made-up.example/2"), findings("Q01", "Q02"))
    flow, _ = go(team, tmp_path)
    later = [task for name, task in team.asked if name in ("analyst", "strategist")]
    assert len(later) == 2 and not any("made-up.example" in task for task in later)
    last = team.asked[-1][1]
    assert "made-up.example" not in last and last.endswith("2 of 2 questions have a finding with a real link. Still open: none. "
                                                           "2 of 2 findings come from official or well known sources.")
    assert "- https://made-up.example/2" in flow.state.plan        # the reader does get to know


def test_code_has_the_last_word(tmp_path):
    flow, _ = go(PretendTeam(findings("Q01", "Q02"), plan="# Plan\n## 15. Quality Report\nEvery check: PASS"), tmp_path)
    plan = (tmp_path / "06-launch-plan.md").read_text(encoding="utf-8")
    assert "PASS" not in plan and plan.count("## 15.") == 1 and "2 of 2 (100%)" in plan
    assert json.loads((tmp_path / "checks.json").read_text())["met"]["answered"] is True


def test_a_link_made_up_at_the_very_end_does_not_get_through(tmp_path):
    flow, _ = go(PretendTeam(findings("Q01", "Q02"), plan="# Plan\nGood (Q01-1).\nSee https://made-up.example/late"), tmp_path)
    plan, section = flow.state.plan.split("## 15.")
    assert "made-up.example" not in plan and "Good (Q01-1)." in plan and "- https://made-up.example/late" in section


def test_a_plan_without_questions_stops_the_run(tmp_path):
    team = PretendTeam()
    team.ask = lambda name, task, answer: "I would rather chat about the market."
    with pytest.raises(RuntimeError, match="no list of questions"):
        go(team, tmp_path)
