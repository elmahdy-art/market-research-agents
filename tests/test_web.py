"""Searching and reading, with a pretend SerpAPI and pretend pages."""
import json
import time
import traceback

import pytest
import requests

from market_agents import web as web_module
from market_agents.web import SearchFailed, Web

RESULTS = {"organic_results": [
    {"link": "https://www.zendesk.com/service/ai/", "title": "Zendesk AI", "snippet": "the maker's page"},
    {"link": "https://www.reuters.com/technology/x", "title": "A Reuters story", "snippet": "news"},
    {"link": "https://www.someblog.example/y", "title": "A blog", "snippet": "blog"},
]}
KEY = "secret-key-123"


class Answer:
    def __init__(self, data=None, text="", code=200, kind="text/html; charset=utf-8", to=None):
        self.data, self.status_code, self.is_redirect = data, code, bool(to)
        self.headers = {"content-type": kind, **({"location": to} if to else {})}
        self.raw = type("Raw", (), {"read": lambda s, size, decode_content: text.encode()[:size]})()

    def json(self):
        if self.data is None:
            raise ValueError("not json")
        return self.data

    def raise_for_status(self):
        if self.status_code >= 400:
            raise requests.HTTPError(f"{self.status_code}")

    def __enter__(self):
        return self

    def __exit__(self, *args):
        pass


@pytest.fixture
def google(monkeypatch):
    """Answers every search with the three results above, and remembers what was asked."""
    asked = []

    def get(address, params=None, **rest):
        asked.append(params)
        return Answer(RESULTS)

    monkeypatch.setattr(web_module.requests, "get", get)
    return asked


@pytest.fixture
def web(tmp_path):
    return Web(KEY, tmp_path / "run" / "receipts.jsonl", ("zendesk.com", "freshworks.com", "rbi.org.in", "gov.in"))


def receipts(web):
    return [json.loads(line) for line in web.receipts.read_text(encoding="utf-8").splitlines()]


@pytest.mark.parametrize("link,rating", [
    ("https://www.zendesk.com/pricing/", "official"),               # a competitor, about itself
    ("https://support.freshworks.com/en/", "official"),
    ("https://m.rbi.org.in/Scripts/x.aspx", "official"),            # a public body from the brief
    ("https://www.sec.gov/edgar", "official"),
    ("https://www.ons.gov.uk/economy", "official"),
    ("https://www.vt.edu/research", "official"),
    ("https://ec.europa.eu/eurostat", "official"),
    ("https://www.reuters.com/technology/x", "known"),
    ("https://www.someblog.example/y", "other"),
    ("https://notzendesk.com/pricing", "other"),                    # ends the same way, is somebody else
    ("https://blog.example/zendesk.com/.gov", "other"),             # only the host counts
    ("", "other"),
])
def test_ratings(web, link, rating):
    assert web.rate(link) == rating


def test_a_search_leaves_a_receipt_and_remembers_its_links(web, google):
    results = web.search("support software India", 3)
    assert [r["rating"] for r in results] == ["official", "known", "other"]
    assert receipts(web) == [{"tool": "search", "asked": "support software India", "results": results}]
    assert web.links["https://www.reuters.com/technology/x"] == "known"
    assert web.links["https://www.zendesk.com/service/ai"] == "official"        # without the closing slash


def test_the_same_search_is_paid_for_once(web, google):
    assert web.search("Zendesk pricing", 3) == web.search("Zendesk pricing", 3)
    assert len(google) == 1 and len(receipts(web)) == 1


def test_the_number_of_results_stays_between_1_and_10(web, google):
    web.search("a", 50)
    web.search("b", 0)
    assert [asked["num"] for asked in google] == [10, 1]
    assert len(web.search("b", 0)) == 1


def test_a_trusted_search_asks_only_trusted_sites(web, google):
    question = "How many Indian banks already use an AI assistant in customer support, by size of bank and region?"
    assert len(web.search_trusted(question, 3)) == 6
    asked = [a["q"] for a in google]
    assert len(asked) == 2 and all("site:" in q for q in asked)
    assert any("site:zendesk.com" in q and "site:rbi.org.in" in q for q in asked)
    assert any("site:gartner.com" in q for q in asked)
    assert all(len(q.split()) <= 32 for q in asked)         # Google reads no more than 32 words


def test_searches_run_side_by_side(web, monkeypatch):
    def slow(*args, **rest):
        time.sleep(0.3)
        return Answer(RESULTS)

    monkeypatch.setattr(web_module.requests, "get", slow)
    started = time.time()
    assert len(web.search_all([f"search {i}" for i in range(9)])) == 9
    assert time.time() - started < 1.5                      # one after the other it would take 2.7 seconds
    assert len(receipts(web)) == 9                          # and no line of the receipts is torn


def test_a_used_up_plan_is_an_error_and_not_an_empty_answer(web, monkeypatch):
    monkeypatch.setattr(web_module.requests, "get", lambda *a, **k: Answer({"error": "Your account has run out of searches."}))
    with pytest.raises(SearchFailed, match="run out of searches"):
        web.search("Zendesk pricing")
    with pytest.raises(SearchFailed, match="run out of searches"):
        web.search_trusted("Zendesk pricing")
    assert not web.receipts.exists() and web.links == {}
    monkeypatch.setattr(web_module.requests, "get", lambda *a, **k: Answer(RESULTS))
    assert web.search("Zendesk pricing")                    # the failure was not remembered as an answer


def test_finding_nothing_is_not_an_error(web, monkeypatch):
    nothing = {"error": "Google hasn't returned any results for this query."}
    monkeypatch.setattr(web_module.requests, "get", lambda *a, **k: Answer(nothing))
    assert web.search("no such thing") == [] and receipts(web)[0]["results"] == []


@pytest.mark.parametrize("problem", [
    requests.ConnectionError(f"Max retries exceeded with url: /search.json?q=x&api_key={KEY}"),
    requests.Timeout(f"https://serpapi.com/search.json?api_key={KEY}"),
    None,                                                   # an answer that is no JSON
])
def test_the_key_never_shows_up_in_an_error(web, monkeypatch, problem):
    def get(*args, **rest):
        if problem:
            raise problem
        return Answer()

    monkeypatch.setattr(web_module.requests, "get", get)
    with pytest.raises(SearchFailed) as caught:
        web.search("x")
    assert KEY not in "".join(traceback.format_exception(caught.value))         # with everything that led to it


@pytest.fixture
def addresses(monkeypatch):
    """Which computer a name leads to, without asking anybody."""
    book = {"localhost": "127.0.0.1", "router.example": "192.168.1.1", "cloud.example": "169.254.169.254"}
    monkeypatch.setattr(web_module.socket, "getaddrinfo",
                        lambda host, port, proto=0: [(2, 1, 6, "", (book.get(host, "93.184.215.14"), port))])


def test_a_page_becomes_plain_text(web, addresses, monkeypatch):
    page = "<html><nav>Menu</nav><p>Pricing   starts\n\n\tat   $49</p><script>var x = 1</script></html>"
    monkeypatch.setattr(web_module.requests, "get", lambda *a, **k: Answer(text=page))
    assert web.read("https://www.zendesk.com/pricing/") == {
        "link": "https://www.zendesk.com/pricing/", "rating": "official", "text": "Pricing starts at $49"}
    assert receipts(web)[0]["tool"] == "page" and web.links["https://www.zendesk.com/pricing"] == "official"


@pytest.mark.parametrize("link", ["http://localhost:8888/", "http://router.example/admin", "http://cloud.example/latest/meta-data"])
def test_pages_on_this_computer_and_its_network_stay_closed(web, addresses, monkeypatch, link):
    monkeypatch.setattr(web_module.requests, "get", lambda *a, **k: pytest.fail("it was opened"))
    with pytest.raises(ValueError, match="public web"):
        web.read(link)


def test_a_redirect_cannot_lead_there_either(web, addresses, monkeypatch):
    def get(link, **rest):
        assert rest["allow_redirects"] is False         # each stop has to be looked at before it is opened
        return Answer(code=302, to="http://router.example/admin")

    monkeypatch.setattr(web_module.requests, "get", get)
    with pytest.raises(ValueError, match="public web"):
        web.read("https://www.someblog.example/y")
    assert web.links == {}


def test_a_redirect_to_a_normal_page_is_followed(web, addresses, monkeypatch):
    answers = {"https://a.example/old": Answer(code=301, to="/new"), "https://a.example/new": Answer(text="<p>Hello</p>")}
    monkeypatch.setattr(web_module.requests, "get", lambda link, **k: answers[link])
    assert web.read("https://a.example/old")["text"] == "Hello"


def test_files_and_other_kinds_of_links_are_refused(web, addresses, monkeypatch):
    for link in ("file:///etc/passwd", "ftp://a.example/file"):
        with pytest.raises(ValueError, match="http and https"):
            web.read(link)
    monkeypatch.setattr(web_module.requests, "get", lambda *a, **k: Answer(text="%PDF", kind="application/pdf"))
    with pytest.raises(ValueError, match="application/pdf"):
        web.read("https://a.example/report.pdf")
