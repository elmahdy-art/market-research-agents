"""The commands: they stop early and say why, and they never spend money without a yes."""
import sys

import pytest

from market_agents import cli, demo


@pytest.fixture
def started(monkeypatch):
    """Notes every run that would have started."""
    runs = []

    def run(brief, settings, folder, loud=False):
        runs.append((brief.product, settings.model, folder))
        raise SystemExit("started")

    monkeypatch.setattr(cli, "run", run)
    return runs


def with_keys(monkeypatch):
    monkeypatch.setenv("ANTHROPIC_API_KEY", "not-a-real-key")
    monkeypatch.setenv("SERPAPI_API_KEY", "not-a-real-key")


def call(monkeypatch, command, *words, said=()):
    answers = iter(said)
    monkeypatch.setattr(sys, "argv", [command.__name__, *words])
    monkeypatch.setattr("builtins.input", lambda question="": next(answers))
    with pytest.raises(SystemExit) as end:
        command()
    return str(end.value)


def test_a_missing_key_is_named_before_any_question(monkeypatch, started):
    for command in (cli.research, cli.chat):         # no answers are prepared, so a question would fail the test
        assert "SERPAPI_API_KEY and ANTHROPIC_API_KEY" in call(monkeypatch, command)
    monkeypatch.setenv("MODEL_PROVIDER", "local")
    assert call(monkeypatch, cli.chat).startswith("Please set SERPAPI_API_KEY in .env first")
    assert "SERPAPI_API_KEY and SEARCH_SERVER_KEY" in call(monkeypatch, cli.server)
    assert not started


@pytest.mark.parametrize("answer", ["", "n", "no", "maybe"])
def test_without_a_yes_nothing_is_spent(monkeypatch, started, answer):
    with_keys(monkeypatch)
    assert call(monkeypatch, cli.research, said=[answer]) == "Nothing was started."
    assert not started


def test_a_yes_or_the_option_starts_it(monkeypatch, started, tmp_path):
    with_keys(monkeypatch)
    out = str(tmp_path / "new")
    assert call(monkeypatch, cli.research, "--out", out, said=["y"]) == "started"
    assert call(monkeypatch, cli.research, "--out", out, "--yes") == "started"
    assert len(started) == 2 and started[0][1] == "claude-sonnet-5-5"


def test_a_finished_run_is_never_overwritten(monkeypatch, started, tmp_path):
    with_keys(monkeypatch)
    (tmp_path / "receipts.jsonl").write_text("")
    assert "already holds a run" in call(monkeypatch, cli.research, "--yes", "--out", str(tmp_path))
    assert not started


@pytest.mark.parametrize("code,trouble", [(200, ""), (301, ""), (403, ""), (429, ""), (404, "error 404"), (500, "error 500")])
def test_which_links_count_as_broken(monkeypatch, code, trouble):
    class Answer:
        status_code = code
        __enter__ = lambda self: self
        __exit__ = lambda self, *args: None

    monkeypatch.setattr(cli.requests, "get", lambda *a, **k: Answer())
    assert cli.trouble("https://a.example") == trouble


def test_a_link_that_does_not_answer_is_broken(monkeypatch):
    def get(*args, **rest):
        raise cli.requests.ConnectionError()

    monkeypatch.setattr(cli.requests, "get", get)
    assert cli.trouble("https://a.example") == "no answer"


def test_the_demo_clears_its_own_leftovers_and_nobody_elses(monkeypatch, tmp_path):
    seen = []

    def run(folder):
        seen.append(folder.exists())
        raise SystemExit("started")

    monkeypatch.setattr(demo, "run", run)
    (tmp_path / "01-questions.md").write_text("from a demo that was stopped halfway")
    assert call(monkeypatch, demo.main, "--out", str(tmp_path)) == "started" and seen == [False]

    tmp_path.mkdir()
    (tmp_path / "receipts.jsonl").write_text("")
    (tmp_path / "my notes.txt").write_text("keep me")
    assert "my notes.txt" in call(monkeypatch, demo.main, "--out", str(tmp_path)) and len(seen) == 1
    assert (tmp_path / "my notes.txt").read_text() == "keep me"
