"""The section about the check: the measured numbers go in, and the model's own marks come out."""
from market_agents.report import checked_section, percent, without_own_verdict

# The first real run, on December 13. The model's own table said 13 of 13, no broken links and under 15 minutes.
FIRST_RUN = {"questions": 13, "answered": 7, "answered_share": 0.538, "open_questions": [3, 9, 10], "findings": 14, "trusted": 4,
             "trusted_share": 0.286, "made_up_links": ["https://www.intercom.com/pricing"], "without_link": 2, "unknown_ids": ["Q07-2"], "rounds": 1, "seconds": 1225.85,
             "met": {"answered": False, "trusted": False, "links": False, "time": False}}


def test_it_says_what_was_measured():
    section = checked_section(FIRST_RUN)
    assert section.startswith("## 15. How this plan was checked")
    for words in ("7 of 13 (53.8%)", "4 of 14 (28.6%)", "| 0 | 1 | missed |", "20.4 minutes", "Still open: Q03, Q09, Q10.",
                  "Findings without any link, also removed: 2.",
                  "The plan refers to findings that do not exist: Q07-2.",
                  "- https://www.intercom.com/pricing"):
        assert words in section
    assert "| met |" not in section


def test_it_says_nothing_about_problems_there_were_not():
    good = {**FIRST_RUN, "answered": 13, "answered_share": 1.0, "open_questions": [], "made_up_links": [], "without_link": 0, "unknown_ids": [],
            "met": dict.fromkeys(("answered", "trusted", "links", "time"), True)}
    section = checked_section(good)
    assert "missed" not in section and "Still open" not in section and "removed" not in section


def test_a_near_miss_is_never_rounded_into_a_hit():
    assert percent(0.783) == "78.3%" and percent(0.798) == "79.8%" and percent(1.0) == "100%" and percent(0) == "0%"


def test_the_models_own_verdict_goes():
    plan = "# Plan\n\n## 14. Sources\nrows\n\n## 15. Quality Gate Report\n| Coverage | 13/13 (100 %) | Pass |\n"
    assert without_own_verdict(plan) == "# Plan\n\n## 14. Sources\nrows"


def test_what_comes_after_the_verdict_stays():
    plan = "# Plan\n## 2. Quality check\nAll good.\n### Details\nReally.\n## 3. The market\nIt grows."
    assert without_own_verdict(plan) == "# Plan\n## 3. The market\nIt grows."


def test_the_word_quality_in_the_plan_is_fine():
    plan = "# Plan\n## 5. The competitors\nTheir quality report is public.\n## 6. Quality of service\nGood."
    assert without_own_verdict(plan) == plan
