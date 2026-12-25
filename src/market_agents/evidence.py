"""The check. No model is asked for an opinion here.

The researcher ends every answer with a list of findings, each with a link. This file compares those links, and every
link in the text around them, with the ones the search tools really returned. It counts which questions got an
answer and takes out the rest. The finished plan is checked in the same way.
"""
import json
import math
import re
from dataclasses import dataclass, field

from .web import link_key

ANSWERED = 0.90          # share of the questions that need a finding with a real link
TRUSTED = 0.80           # share of the findings that should come from official or known sources
MINUTES = 15

# Models like to type a dash that only looks like a hyphen. In December that turned 15 of 15 answers into 5.
DASHES = str.maketrans({c: "-" for c in "\u2010\u2011\u2012\u2013\u2014\u2015\u2212"})
LINK = re.compile(r"https?://[^\s<>|\"'`*\])]+")


def listed(answer):
    """The list at the end of an answer: the last json block, if it is a list of objects."""
    blocks = re.findall(r"```json\s*(.*?)```", answer, flags=re.S | re.I)
    try:
        found = json.loads(blocks[-1]) if blocks else []
    except json.JSONDecodeError:
        return []
    return [item for item in found if isinstance(item, dict)] if isinstance(found, list) else []


def number(question):
    """3 for Q03, for Q3 and for "Question 3"."""
    digits = re.search(r"\d+", str(question or ""))
    return int(digits.group()) if digits else None


def questions_in(plan):
    return sorted({number(q.get("question")) for q in listed(plan)} - {None})


def rounded(share):
    """Three decimals, and a half goes up. Python's own round() disagrees with n8n's JavaScript about 13 of 16."""
    return math.floor(share * 1000 + 0.5) / 1000


def has_link(finding):
    """Models also write "not found" where the link belongs."""
    return str(finding.get("link") or "").strip().lower().startswith(("http://", "https://"))


def ids(findings):
    return {str(f["id"]).translate(DASHES) for f in findings if f.get("id")}


def links_in(text):
    return [link.replace("\\", "").rstrip(".,;:") for link in LINK.findall(text)]


@dataclass
class Review:
    """What the check found, over one or two rounds of research and in the finished plan."""
    questions: list
    kept: list = field(default_factory=list)       # findings whose link a tool returned
    cut: list = field(default_factory=list)        # findings whose link no tool returned, or without a link
    texts: list = field(default_factory=list)      # what the researcher wrote, without anything that was cut
    links: dict = field(default_factory=dict)      # every link the tools returned, with its rating
    made_up: dict = field(default_factory=dict)    # links the agents wrote and no tool returned
    unknown_ids: list = field(default_factory=list)
    rounds: int = 0

    def add(self, answer, links):
        """Check one more answer from the researcher. links maps every link the tools returned to its rating."""
        self.rounds, self.links = self.rounds + 1, links
        answer, kept, cut = self._with_new_ids(answer), [], []
        for finding in listed(answer):
            rating = links.get(link_key(finding.get("link")))
            (kept if rating else cut).append({**finding, "rating": rating})
            if not rating and has_link(finding):
                self.made_up.setdefault(link_key(finding["link"]), finding["link"].strip())
        self.kept += kept
        self.cut += cut
        self.texts.append(self._clean(re.sub(r"```json.*?```", "", answer, flags=re.S | re.I), ids(cut) - ids(kept)))

    def check_plan(self, plan):
        """The finished plan goes through the same check, because a model can still make something up at the end."""
        plan = self._clean(plan)
        self.unknown_ids = sorted(set(re.findall(r"\bQ\d+-\d+b?\b", plan.translate(DASHES))) - ids(self.kept))
        return plan

    def _clean(self, text, names=frozenset()):
        """Takes out every line with a link that no tool returned, or with the id of a finding that was cut."""
        good = []
        for line in text.split("\n"):
            strangers = [link for link in links_in(line) if link_key(link) not in self.links]
            for link in strangers:
                self.made_up.setdefault(link_key(link), link)
            if not strangers and not names & set(re.findall(r"[\w-]+", line.translate(DASHES))):
                good.append(line)
        return "\n".join(good).strip()

    def _with_new_ids(self, answer):
        """Both rounds may start counting at 1, so an id that is taken gets a letter."""
        for name in ids(self.kept) & ids(listed(answer)):
            answer = re.sub(rf"(?<![\w-]){re.escape(name)}(?![\w-])", name + "b", answer)
        return answer

    @property
    def answered(self):
        return sorted({number(f.get("question")) for f in self.kept} & set(self.questions))

    @property
    def open(self):
        return [q for q in self.questions if q not in self.answered]

    @property
    def made_up_links(self):
        return list(self.made_up.values())

    def numbers(self, seconds=None):
        """Everything the check measured, for checks.json and for the table in the plan."""
        trusted = sum(f["rating"] != "other" for f in self.kept)
        answered_share = len(self.answered) / len(self.questions) if self.questions else 0
        trusted_share = trusted / len(self.kept) if self.kept else 0
        met = {"answered": answered_share >= ANSWERED, "trusted": trusted_share >= TRUSTED, "links": not self.made_up}
        if seconds is not None:
            met["time"] = seconds < MINUTES * 60
        return {"questions": len(self.questions), "answered": len(self.answered),
                "answered_share": rounded(answered_share), "open_questions": self.open,
                "findings": len(self.kept), "trusted": trusted, "trusted_share": rounded(trusted_share),
                "made_up_links": self.made_up_links, "without_link": sum(not has_link(f) for f in self.cut),
                "unknown_ids": self.unknown_ids, "rounds": self.rounds, "seconds": seconds, "met": met}

    @property
    def enough(self):
        return self.numbers()["met"]["answered"]

    def summary(self):
        """What the planner is told about the check. The made up links are left out, so it can't repeat them."""
        n = self.numbers()
        still_open = ", ".join(f"Q{q:02d}" for q in self.open) or "none"
        return (f"{n['answered']} of {n['questions']} questions have a finding with a real link. Still open: {still_open}. "
                f"{n['trusted']} of {n['findings']} findings come from official or well known sources.")

    def as_text(self):
        """The research the analyst gets to see."""
        note = f"(Findings that code removed, because they had no link that a tool had returned: {len(self.cut)}.)\n\n" if self.cut else ""
        findings = [{k: f.get(k) for k in ("id", "question", "claim", "link")} for f in self.kept]
        return "\n\n".join(self.texts) + f"\n\n{note}```json\n{json.dumps(findings, indent=1, ensure_ascii=False)}\n```"
