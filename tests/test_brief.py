"""The brief, from a file and from the chat."""
import pytest

from market_agents.brief import Brief, competitors_from
from market_agents.cli import EXAMPLE, ask_for_brief


def test_the_example_brief():
    brief = Brief.load(EXAMPLE)
    assert brief.official_sites == ["freshworks.com", "zendesk.com", "intercom.com", "gov.in", "rbi.org.in"]
    assert "Competitors: Freshworks (freshworks.com), Zendesk (zendesk.com), Intercom (intercom.com)" in brief.as_text()


@pytest.mark.parametrize("typed,expected", [
    ("Zendesk zendesk.com, Intercom intercom.com", [("Zendesk", "zendesk.com"), ("Intercom", "intercom.com")]),
    ("Zendesk (https://www.Zendesk.com/pricing)", [("Zendesk", "zendesk.com")]),
    ("Help Scout helpscout.com, Notepad", [("Help Scout", "helpscout.com"), ("Notepad", "")]),
    ("intercom.com,", [("intercom.com", "intercom.com")]),
])
def test_competitors_the_way_people_type_them(typed, expected):
    assert [(c.name, c.site) for c in competitors_from(typed)] == expected


def test_the_chat_asks_again_only_for_what_it_needs(capsys):
    typed = iter(["", "A tea shop finder", "Maps", "Japan", "Tourists", "Teamap teamap.example", ""])
    brief = ask_for_brief(lambda question: next(typed))
    assert (brief.product, brief.region, brief.buyers) == ("A tea shop finder", "Japan", "Tourists")
    assert brief.official_sites == ["teamap.example"] and brief.public_bodies == []
    assert "I need an answer" in capsys.readouterr().out
