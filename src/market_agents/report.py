"""The last section of the plan, which says how well it was researched. Code writes it, never the model.

On the first run the model wrote this section itself. It had been given the measured numbers and still reported
that every check had passed.
"""
import re

HEADING = "## 15. How this plan was checked"
OWN_VERDICT = re.compile(r"^(#{1,4})[^\n]*\b(quality (gate|check|report|assurance)s?|how this (plan|report) was checked)\b[^\n]*$",
                         flags=re.I | re.M)


def percent(share):
    """78.3% and not 78%, so that a near miss never reads as a hit."""
    return f"{share * 100:.1f}".removesuffix(".0") + "%"


def without_own_verdict(plan):
    """Takes out a section in which the model marks its own work, up to the next heading of the same level."""
    while found := OWN_VERDICT.search(plan):
        after = re.search(rf"^#{{1,{len(found[1])}}} ", plan[found.end():], flags=re.M)
        plan = plan[:found.start()] + (plan[found.end() + after.start():] if after else "")
    return plan.rstrip()


def checked_section(n):
    """The table, from the numbers in evidence.Review.numbers()."""
    def row(name, target, measured, met):
        return f"| {name} | {target} | {measured} | {'met' if met else 'missed'} |"

    met = n["met"]
    lines = [HEADING, "",
             "Code wrote this section. It compared the links in the research with the links the search tools returned.", "",
             "| Check | Target | Measured | Result |", "|---|---|---|---|",
             row("Questions answered with a real source", "90% or more",
                 f"{n['answered']} of {n['questions']} ({percent(n['answered_share'])})", met["answered"]),
             row("Findings from official or well known sources", "80% or more",
                 f"{n['trusted']} of {n['findings']} ({percent(n['trusted_share'])})", met["trusted"]),
             row("Links that no search had returned", "0", len(n["made_up_links"]), met["links"])]
    if n["seconds"] is not None:
        lines.append(row("Time from the brief to this plan", "under 15 minutes", f"{n['seconds'] / 60:.1f} minutes", met["time"]))
    if n["open_questions"]:
        lines += ["", "Still open: " + ", ".join(f"Q{q:02d}" for q in n["open_questions"]) + "."]
    if n["made_up_links"]:
        lines += ["", "The agents wrote these links, but no search had returned them. "
                      "Code removed them, and the lines they were in:", ""] + [f"- {link}" for link in n["made_up_links"]]
    if n["without_link"]:
        lines += ["", f"Findings without any link, also removed: {n['without_link']}."]
    if n["unknown_ids"]:
        lines += ["", f"The plan refers to findings that do not exist: {', '.join(n['unknown_ids'])}."]
    return "\n".join(lines)
