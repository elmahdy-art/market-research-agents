"""The way from a brief to a launch plan, as a CrewAI Flow.

    questions    the planner turns the brief into 10 to 15 questions
    research     the researcher answers them with the search tools
    check        code compares the links with the receipts. Too many open questions: one more round of research
    analysis     the analyst reads only what passed the check
    strategy     the strategist
    plan         the planner writes the document, and code adds the section about how it was checked
"""
import json
import time
from pathlib import Path
from typing import Any

from crewai.flow import Flow, listen, or_, router, start
from pydantic import BaseModel

from . import evidence, prompts, report
from .brief import Brief


class Papers(BaseModel):
    """What the agents have written so far."""
    questions: str = ""
    analysis: str = ""
    strategy: str = ""
    plan: str = ""


class LaunchPlanFlow(Flow[Papers]):
    _skip_auto_memory = True        # CrewAI would open a memory database that nothing here uses

    brief: Brief
    team: Any
    links: Any                      # every link the search tools have returned, with its rating (web.Web.links)
    folder: Path
    review: Any = None
    seconds: float = 0

    @start()
    def ask_questions(self):
        self._started = time.time()
        self.folder.mkdir(parents=True, exist_ok=True)
        self._say("The planner writes the research questions")
        plan = self.team.ask("planner", prompts.questions(self.brief.as_text()), "the research questions")
        self._save("01-questions.md", plan)
        numbers = evidence.questions_in(plan)
        if not numbers:
            raise RuntimeError(f"The planner's answer has no list of questions. See {self.folder / '01-questions.md'}")
        self.state.questions = plan
        self.review = evidence.Review(numbers)
        self._say(f"{len(numbers)} questions")

    @listen(ask_questions)
    def research(self):
        self._say("The researcher searches")
        self._look(prompts.research(self.brief.as_text(), self.state.questions))

    @listen("look again")
    def research_again(self):
        still_open = ", ".join(f"Q{q:02d}" for q in self.review.open)
        self._say(f"Not enough. The researcher looks again for {still_open}")
        first_task = prompts.research(self.brief.as_text(), self.state.questions)
        self._look(prompts.second_look(first_task, still_open))

    @router(or_(research, research_again))
    def enough(self):
        return "go on" if self.review.enough or self.review.rounds > 1 else "look again"

    @listen("go on")
    def analyse(self):
        self._save("03-checked-research.md", self.review.as_text())
        self._say("The analyst reads what passed the check")
        self.state.analysis = self.team.ask("analyst", prompts.analysis(self.review.as_text()), "the analysis")
        self._save("04-analysis.md", self.state.analysis)

    @listen(analyse)
    def plan_strategy(self):
        self._say("The strategist plans the launch")
        task = prompts.strategy(self.brief.as_text(), self.review.as_text(), self.state.analysis)
        self.state.strategy = self.team.ask("strategist", task, "the strategy")
        self._save("05-strategy.md", self.state.strategy)

    @listen(plan_strategy)
    def write_plan(self):
        self._say("The planner writes the document")
        task = prompts.plan(self.brief.as_text(), self.state.questions, self.review.as_text(), self.state.analysis,
                            self.state.strategy, self.review.summary())
        plan = self.team.ask("planner", task, "the launch plan")
        plan = self.review.check_plan(report.without_own_verdict(plan))
        self.seconds = round(time.time() - self._started, 1)
        numbers = self.review.numbers(self.seconds)
        self.state.plan = f"{plan}\n\n{report.checked_section(numbers)}\n"
        self._save("06-launch-plan.md", self.state.plan)
        self._save("checks.json", json.dumps(numbers, indent=1))
        self._save("findings.json", json.dumps({"kept": self.review.kept, "cut": self.review.cut}, indent=1, ensure_ascii=False))
        return self.state.plan

    def _look(self, task):
        """One round of research, and the check right after it."""
        answer = self.team.ask("researcher", task, "the findings, each with its link")
        self.review.add(answer, self.links)
        self._save("02-research.md" if self.review.rounds == 1 else "02-research-second-look.md", answer)
        n = self.review.numbers()
        self._say(f"Code checked it: {n['answered']} of {n['questions']} questions answered, "
                  f"{n['trusted']} of {n['findings']} findings from sources to trust, made up links: {len(n['made_up_links'])}")

    def _save(self, name, text):
        (self.folder / name).write_text(text, encoding="utf-8")

    def _say(self, text):
        minutes, seconds = divmod(int(time.time() - self._started), 60)
        print(f"{minutes:3d}:{seconds:02d}  {text}", flush=True)
