"""The web as the agents see it: Google results through SerpAPI, and single pages.

Every answer is written down in receipts.jsonl, and every link in it is remembered. That is how evidence.py
can tell a link the agents found from one they made up.
"""
import ipaddress
import json
import re
import socket
import threading
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urljoin, urlsplit

import requests
from bs4 import BeautifulSoup

SERPAPI = "https://serpapi.com/search.json"
PATIENCE = 20                    # seconds for one search or page. CrewAI gives up on a tool after 30
BIGGEST_PAGE = 3_000_000         # bytes
BROWSER = {"User-Agent": "market-research-agents/1.0"}

# News and analysts whose name is enough. Eleven, because Google reads 32 words of a search at most.
KNOWN = ("reuters.com", "apnews.com", "bloomberg.com", "ft.com", "economist.com", "gartner.com", "forrester.com",
         "idc.com", "mckinsey.com", "bcg.com", "deloitte.com")
PUBLIC = re.compile(r"(^|\.)(gov|edu|int|europa\.eu)$|\.(gov|ac|edu)\.[a-z]{2}$")


class SearchFailed(RuntimeError):
    """The search service refused or did not answer. Not the same as finding nothing."""


def link_key(link):
    """Two spellings of one address: capitals and a closing slash make no difference."""
    return str(link or "").strip().rstrip("/").lower()


def belongs_to(host, sites):
    return any(host == site or host.endswith("." + site) for site in sites)


class Web:
    def __init__(self, serpapi_key, receipts, official=()):
        self.serpapi_key = serpapi_key
        self.receipts = Path(receipts)
        self.official = tuple(official)
        self.links = {}             # every link a tool returned in this run, with its rating
        self._searches = {}         # searches already paid for in this run
        self._lock = threading.Lock()

    def rate(self, link):
        """official: the competitors themselves and public bodies. known: named news and analysts. other: the rest."""
        host = (urlsplit(link or "").hostname or "").lower()
        if belongs_to(host, self.official) or PUBLIC.search(host):
            return "official"
        return "known" if belongs_to(host, KNOWN) else "other"

    # Searching

    def search(self, words, count=5):
        """One Google search. Asked twice, it answers from memory the second time."""
        count = max(1, min(int(count), 10))
        with self._lock:
            if (words, count) in self._searches:
                return self._searches[words, count]
        today = datetime.now(timezone.utc).date().isoformat()
        results = [{"title": r.get("title", ""), "link": r["link"], "text": r.get("snippet", ""),
                    "rating": self.rate(r["link"]), "found_on": today}
                   for r in self._google(words, count)[:count] if r.get("link")]
        with self._lock:
            self._searches[words, count] = results
        self._write_down("search", words, results)
        return results

    def search_all(self, searches, count=5):
        """Several searches side by side, so that a tool with nine of them still answers in time."""
        with ThreadPoolExecutor(max_workers=12) as pool:
            return list(pool.map(lambda words: self.search(words, count), searches))

    def search_trusted(self, words, count=5):
        """The same search in the official sites, and in the known news and analysts."""
        short = " ".join(words.split()[:10])
        groups = [g for g in (self.official[:11], KNOWN) if g]
        searches = [f"{short} ({' OR '.join('site:' + site for site in group)})" for group in groups]
        return [result for results in self.search_all(searches, count) for result in results]

    def _google(self, words, count):
        ask = {"engine": "google", "q": words, "num": count, "api_key": self.serpapi_key}
        try:
            answer = requests.get(SERPAPI, params=ask, timeout=PATIENCE).json()
        except (requests.RequestException, ValueError) as problem:
            # The full message can hold the address of the request, and the key is part of that address.
            raise SearchFailed(f"SerpAPI did not answer ({type(problem).__name__})") from None
        error = str(answer.get("error", ""))
        if error and "returned any results" not in error:
            raise SearchFailed(f"SerpAPI: {error}")
        return answer.get("organic_results", [])

    # Reading

    def read(self, link, limit=12000):
        """The text of one page, without menus and scripts."""
        soup = BeautifulSoup(self._open(link), "html.parser")
        for part in soup(["script", "style", "noscript", "nav", "footer"]):
            part.decompose()
        text = " ".join(soup.get_text(" ").split())
        page = {"link": link, "rating": self.rate(link)}
        self._write_down("page", link, [page])
        return {**page, "text": text[:max(1000, min(int(limit), 30000))]}

    def _open(self, link):
        """Opens public pages only. The address comes from a model that has been reading strangers' pages,
        so it must not lead to this computer or to the network it is in."""
        for _ in range(6):
            place = urlsplit(link)
            if place.scheme not in ("http", "https") or not place.hostname:
                raise ValueError("Only http and https links can be opened")
            port = place.port or (443 if place.scheme == "https" else 80)
            for found in socket.getaddrinfo(place.hostname, port, proto=socket.IPPROTO_TCP):
                if not ipaddress.ip_address(found[4][0].split("%")[0]).is_global:
                    raise ValueError("That address is not on the public web")
            with requests.get(link, headers=BROWSER, timeout=PATIENCE, allow_redirects=False, stream=True) as answer:
                if answer.is_redirect:
                    link = urljoin(link, answer.headers["location"])
                    continue
                answer.raise_for_status()
                kind = answer.headers.get("content-type", "text/html").split(";")[0]
                if not kind.startswith("text/") and "html" not in kind:
                    raise ValueError(f"That link is a file ({kind}) and not a page")
                return answer.raw.read(BIGGEST_PAGE, decode_content=True)
        raise ValueError("Too many redirects")

    # Remembering

    def _write_down(self, tool, asked, results):
        with self._lock:
            for result in results:
                self.links[link_key(result["link"])] = result["rating"]
            self.receipts.parent.mkdir(parents=True, exist_ok=True)
            with open(self.receipts, "a", encoding="utf-8") as file:
                file.write(json.dumps({"tool": tool, "asked": asked, "results": results}) + "\n")
