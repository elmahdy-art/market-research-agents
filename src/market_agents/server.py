"""The search server: eight tools for the researcher, spoken in MCP.

CrewAI and n8n both connect to it, so both versions search in the same way and leave the same receipts.
"""
import hmac
import socket
import threading
import time
from contextlib import contextmanager

import uvicorn
from mcp.server.fastmcp import FastMCP
from starlette.datastructures import Headers
from starlette.responses import PlainTextResponse

from .web import link_key


def build_tools(web, host="127.0.0.1"):
    server = FastMCP("market-research", host=host, stateless_http=True, json_response=True, log_level="WARNING")

    @server.tool()
    def search_trusted(words: str, count: int = 5) -> dict:
        """Search only the places you can quote: the competitors' own sites, public bodies, and well known news and analysts. Use this first, for every question. Type what you would type into Google, in at most ten words, because the rest is not used."""
        return {"results": web.search_trusted(words, count)}

    @server.tool()
    def search_web(words: str, count: int = 5) -> dict:
        """Search the whole web, for what search_trusted does not find."""
        return {"results": web.search(words, count)}

    @server.tool()
    def market_overview(product: str, market: str, region: str) -> dict:
        """Three searches on a market: its size and forecast, what drives it, and what makes companies hesitate."""
        return together(web, {"size": f"{market} {region} market size forecast",
                              "drivers": f"why companies in {region} invest in {market}",
                              "doubts": f"{product} concerns before buying {region}"})

    @server.tool()
    def compare_competitors(competitors: list[str], product: str, region: str = "") -> dict:
        """What each competitor sells, who it is for, and how others compare it. Up to eight competitors."""
        return together(web, {f"{name}: {part}": words for name in competitors[:8] for part, words in {
            "what it sells": f"{name} {product} features {region}",
            "who it is for": f"{name} customers case study {region}",
            "compared": f"{name} alternatives {product} comparison"}.items()}, count=4)

    @server.tool()
    def find_prices(competitors: list[str], category: str) -> dict:
        """Search for the public price list of each competitor. Up to eight. Open the pages with read_page afterwards."""
        return together(web, {name: f"{name} pricing plans {category} per month" for name in competitors[:8]})

    @server.tool()
    def buyer_needs(buyers: str, product: str, region: str = "") -> dict:
        """Three searches on the people who buy: what bothers them, how they choose, and why they say no."""
        return together(web, {"problems": f"{buyers} {region} customer service problems",
                              "how they choose": f"how {buyers} choose {product}",
                              "why they say no": f"{buyers} reasons against {product}"})

    @server.tool()
    def read_page(link: str, max_characters: int = 12000) -> dict:
        """Open one web page and read its text. For prices, always read the competitor's own page."""
        return web.read(link, max_characters)

    @server.tool()
    def rate_sources(links: list[str]) -> dict:
        """Look at your links before you hand in: how each one is rated, and whether a tool returned it in this run."""
        return {"links": [{"link": link, "rating": web.rate(link), "returned_by_a_tool": link_key(link) in web.links}
                          for link in links]}

    return server


def together(web, searches, count=5):
    """Runs named searches at the same time and gives the results back under the same names."""
    return dict(zip(searches, web.search_all(list(searches.values()), count)))


class KeyCheck:
    """Turns away every request that does not carry the shared key."""

    def __init__(self, app, key):
        if not key:
            raise ValueError("The search server needs a key")
        self.app, self.key = app, f"Bearer {key}".encode()

    async def __call__(self, scope, receive, send):
        if scope["type"] == "http":
            sent = Headers(scope=scope).get("authorization", "").encode()
            if not hmac.compare_digest(sent, self.key):
                await PlainTextResponse("The key is missing or wrong.", status_code=401)(scope, receive, send)
                return
        await self.app(scope, receive, send)


def build_app(web, key, host="127.0.0.1"):
    return KeyCheck(build_tools(web, host).streamable_http_app(), key)


@contextmanager
def running(web, key, port=0):
    """The server in the background, for as long as the block runs. Gives its address. Port 0 is any free port."""
    listener = socket.create_server(("127.0.0.1", port))
    server = uvicorn.Server(uvicorn.Config(build_app(web, key), log_level="warning"))
    thread = threading.Thread(target=server.run, kwargs={"sockets": [listener]}, daemon=True)
    thread.start()
    while not server.started:
        if not thread.is_alive():
            raise RuntimeError("The search server did not start")
        time.sleep(0.05)
    try:
        yield f"http://127.0.0.1:{listener.getsockname()[1]}/mcp"
    finally:
        server.should_exit = True
        thread.join(timeout=10)
