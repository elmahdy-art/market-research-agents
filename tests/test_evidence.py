"""The check: which findings have a real link, which questions are answered, and what is taken out."""
import json

from market_agents.evidence import Review, listed, number, questions_in

PLAN = """The planner's words...
```json
[{"question": "Q01", "text": "Market size?"}, {"question": "Q02", "text": "What bothers buyers?"},
 {"question": "Q03", "text": "Prices?"}, {"question": "Q04", "text": "Rules?"}]
```"""

# What the tools returned in this run, with a rating for each link.
LINKS = {
    "https://www.rbi.org.in/report": "official",
    "https://blog.example.com/post": "other",
    "https://www.zendesk.com/pricing": "official",
}


def answer(*findings, text="The researcher's words."):
    return f"{text}\n```json\n{json.dumps(findings)}\n```"


def finding(name, link, claim="something"):
    return {"id": name, "question": name.split("-")[0], "claim": claim, "link": link}


GOOD = [finding("Q01-1", "https://www.rbi.org.in/report"), finding("Q02-1", "https://blog.example.com/post"),
        finding("Q03-1", "https://WWW.ZENDESK.COM/pricing/")]       # capitals and a slash make no difference
MADE_UP = finding("Q04-1", "https://made-up.example.org/law")


def reviewed(*answers):
    review = Review(questions_in(PLAN))
    for one in answers:
        review.add(one, LINKS)
    return review


def test_only_links_a_tool_returned_count():
    n = reviewed(answer(*GOOD, MADE_UP)).numbers(600)
    assert (n["questions"], n["answered"], n["answered_share"], n["open_questions"]) == (4, 3, 0.75, [4])
    assert (n["findings"], n["trusted"], n["trusted_share"]) == (3, 2, 0.667)
    assert n["made_up_links"] == ["https://made-up.example.org/law"]
    assert n["met"] == {"answered": False, "trusted": False, "links": False, "time": True}


def test_everything_met():
    review = Review([1, 3])
    review.add(answer(GOOD[0], GOOD[2], finding("Q01-2", "https://www.reuters.com/x")), {**LINKS, "https://www.reuters.com/x": "known"})
    assert review.numbers(899)["met"] == {"answered": True, "trusted": True, "links": True, "time": True}
    assert review.numbers(900)["met"]["time"] is False


def test_nothing_found_is_not_a_pass():
    n = reviewed("I found nothing, and there is no list.").numbers()
    assert n["findings"] == 0 and n["answered"] == 0
    assert not n["met"]["answered"] and not n["met"]["trusted"] and "time" not in n["met"]


def test_a_finding_without_a_link_is_cut_but_is_no_made_up_link():
    # gpt-oss lists what it did not find, with an empty link or a remark in its place.
    bare = [{"id": f"Q0{i}-1", "question": f"Q0{i}", "claim": "trust me", "link": link} for i, link in ((1, None), (2, "not found"), (3, ""))]
    review = reviewed(answer(*bare, {"question": "Q04", "claim": "me too"}))
    n = review.numbers()
    assert review.kept == [] and n["answered"] == 0
    assert n["made_up_links"] == [] and n["without_link"] == 4 and n["met"]["links"]


def test_a_finding_for_a_question_nobody_asked_answers_nothing():
    review = reviewed(answer(finding("Q99-1", "https://www.rbi.org.in/report")))
    assert len(review.kept) == 1 and review.answered == []


def test_question_numbers_survive_odd_spellings():
    # In a real run the model typed a dash that only looks like a hyphen, and 15 of 15 answers were read as 5.
    assert [number(q) for q in ("Q03", "Q3", "RQ\u201103", "Question 3", 3)] == [3] * 5
    assert number(None) is None and number("none") is None


def test_the_last_list_counts_and_broken_ones_do_not_crash():
    assert listed('```json\n[{"a": 1}]\n```\nmore\n```json\n[{"b": 2}]\n```') == [{"b": 2}]
    assert listed("```json\n[{not json\n```") == [] and listed("no list at all") == []
    assert listed('```json\n{"a": 1}\n```') == [] and listed('```json\n["a", {"b": 2}]\n```') == [{"b": 2}]


def test_the_analyst_sees_nothing_of_a_cut_finding():
    text = ("| Q01-1 | real | https://www.rbi.org.in/report |\n"
            "| Q04-1 | invented | https://made-up.example.org/law |\n"
            "The law is strict (Q04\u20111).\n"
            "More at [the law](https://made-up.example.org/law).")
    seen = reviewed(answer(*GOOD, MADE_UP, text=text)).as_text()
    assert "made-up.example.org" not in seen and "strict" not in seen and "invented" not in seen
    assert "| Q01-1 | real | https://www.rbi.org.in/report |" in seen
    assert [f["id"] for f in listed(seen)] == ["Q01-1", "Q02-1", "Q03-1"]
    assert "code removed" in seen and ": 1.)" in seen


def test_cutting_one_finding_leaves_its_neighbours_alone():
    lines = "Bad one (Q03-1).\nGood one (Q03-10).\nSee https://shop.example/plans.\nSee https://shop.example/plans/team."
    review = Review([3])
    review.add(answer(finding("Q03-1", "https://shop.example/plans"), finding("Q03-10", "https://shop.example/plans/team"), text=lines),
               {"https://shop.example/plans/team": "official"})
    assert review.texts == ["Good one (Q03-10).\nSee https://shop.example/plans/team."]


def test_a_made_up_link_in_the_running_text_is_caught_too():
    # It is not in the list of findings, so only the text itself gives it away.
    text = ("Prices are at https://www.zendesk.com/pricing.\nThe law is at https://made-up.example.org/law.\n"
            "[Again](https://made-up.example.org/law) and https://blog.example.com/post\\_two.")
    review = reviewed(answer(*GOOD, text=text))
    assert review.made_up_links == ["https://made-up.example.org/law", "https://blog.example.com/post_two"]
    assert "zendesk.com/pricing." in review.as_text() and "made-up" not in review.as_text() and "post" not in review.texts[0]
    assert not review.numbers()["met"]["links"] and len(review.kept) == 3


def test_the_finished_plan_is_checked_as_well():
    review = reviewed(answer(*GOOD))
    plan = "# Plan\nTrue (Q01-1).\nTrue too, https://blog.example.com/post\nNew: https://made-up.example.org/deal\nOdd (Q07\u20112)."
    assert review.check_plan(plan) == "# Plan\nTrue (Q01-1).\nTrue too, https://blog.example.com/post\nOdd (Q07\u20112)."
    n = review.numbers()
    assert n["made_up_links"] == ["https://made-up.example.org/deal"] and not n["met"]["links"]
    assert n["unknown_ids"] == ["Q07-2"]


def test_a_second_round_fills_the_gaps():
    review = reviewed(answer(*GOOD, MADE_UP))
    assert not review.enough and review.open == [4]
    review.add(answer(finding("Q04-1", "https://www.rbi.org.in/report"), text="Found the rule (Q04-1)."), LINKS)
    assert review.enough and review.open == [] and review.rounds == 2
    assert "Found the rule (Q04-1)." in review.as_text()        # the first Q04-1 was cut, this one is real
    assert review.made_up_links == ["https://made-up.example.org/law"]      # and the report still says so


def test_two_rounds_never_share_an_id():
    review = reviewed(answer(*GOOD))
    review.add(answer(finding("Q01-1", "https://blog.example.com/post", "a new fact"), text="New (Q01-1), not (Q01-10)."), LINKS)
    assert [f["id"] for f in review.kept] == ["Q01-1", "Q02-1", "Q03-1", "Q01-1b"]
    assert "New (Q01-1b), not (Q01-10)." in review.as_text()
