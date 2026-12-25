"""The search server, over a real connection where it matters."""
import asyncio
import json

import pytest
import requests
from mcp import ClientSession
from mcp.client.streamable_http import streamablehttp_client

from market_agents.demo import BELAY_PRICES, BRIEF, COUNT, PAGES
from market_agents.pretend import PretendWeb
from market_agents.server import KeyCheck, build_tools, running
from market_agents.web import SearchFailed

TOOLS = ["search_trusted", "search_web", "market_overview", "compare_competitors", "find_prices", "buyer_needs", "read_page",
         "rate_sources"]


@pytest.fixture
def web(tmp_path):
    return PretendWeb(PAGES, tmp_path / "receipts.jsonl", BRIEF.official_sites)


def talk(address, key, *calls):
    """Opens one MCP session, lists the tools and calls some of them."""
    async def session():
        async with streamablehttp_client(address, headers={"Authorization": f"Bearer {key}"}) as (read, write, _):
            async with ClientSession(read, write) as client:
                await client.initialize()
                tools = (await client.list_tools()).tools
                return tools, [await client.call_tool(name, given) for name, given in calls]
    return asyncio.run(session())


def test_eight_tools_that_explain_themselves(web):
    with running(web, "key") as address:
        tools, _ = talk(address, "key")
    assert [t.name for t in tools] == TOOLS
    assert all(len(t.description) > 40 for t in tools)
    trusted = next(t for t in tools if t.name == "search_trusted")
    assert "ten words" in trusted.description and list(trusted.inputSchema["properties"]) == ["words", "count"]


def test_the_tools_answer(web):
    names = [c.name for c in BRIEF.competitors]
    with running(web, "key") as address:
        _, answers = talk(
            address, "key",
            ("search_trusted", {"words": "climbing gyms in Portugal"}),
            ("find_prices", {"competitors": names, "category": "booking software"}),
            ("compare_competitors", {"competitors": names, "product": "booking software"}),
            ("read_page", {"link": BELAY_PRICES}),
            ("rate_sources", {"links": [COUNT, "https://made-up.example/x"]}))
    assert not any(a.isError for a in answers)
    trusted, prices, compared, page, rated = (json.loads(a.content[0].text) for a in answers)
    assert [r["link"] for r in trusted["results"]] == [COUNT]
    assert set(prices) == set(names) and prices["Belaybook"][0]["link"] == BELAY_PRICES
    assert len(compared) == 6 and "39 euros" in page["text"]
    assert [(r["rating"], r["returned_by_a_tool"]) for r in rated["links"]] == [("official", True), ("other", False)]


def test_no_more_than_eight_competitors(web, monkeypatch):
    asked = []
    monkeypatch.setattr(web, "search_all", lambda searches, count: asked.extend(searches) or [[] for _ in searches])
    tools = build_tools(web)
    many = [f"C{i}" for i in range(20)]
    asyncio.run(tools.call_tool("find_prices", {"competitors": many, "category": "x"}))
    assert len(asked) == 8
    asyncio.run(tools.call_tool("compare_competitors", {"competitors": many, "product": "x"}))
    assert len(asked) == 8 + 24


def test_a_failed_search_reaches_the_agent_as_an_error(web, monkeypatch):
    def no_searches_left(*args):
        raise SearchFailed("SerpAPI: Your account has run out of searches.")

    monkeypatch.setattr(web, "_google", no_searches_left)
    with running(web, "key") as address:
        _, (answer,) = talk(address, "key", ("search_web", {"words": "anything"}))
    assert answer.isError and "run out of searches" in answer.content[0].text


def test_nobody_gets_in_without_the_key(web):
    with running(web, "the-key") as address:
        for headers in ({}, {"Authorization": "Bearer wrong"}, {"Authorization": "the-key"}):
            assert requests.post(address, json={}, headers=headers, timeout=5).status_code == 401
        assert requests.post(address, json={}, headers={"Authorization": "Bearer the-key"}, timeout=5).status_code != 401


def test_the_server_never_runs_without_a_key():
    with pytest.raises(ValueError, match="needs a key"):
        KeyCheck(None, "")
