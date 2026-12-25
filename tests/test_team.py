"""The model: what is sent to Claude, and what to a model on your own computer. Nothing is sent here."""
import pytest

from market_agents import team
from market_agents.settings import Settings


@pytest.fixture
def claude_request(monkeypatch):
    monkeypatch.setenv("ANTHROPIC_API_KEY", "not-a-real-key")

    def build(**settings):
        model = team.build_model(Settings(**settings))
        return model, model._prepare_completion_params([{"role": "user", "content": "hi"}])
    return build


def test_claude_gets_a_set_amount_of_thinking_and_no_temperature(claude_request):
    model, request = claude_request(effort="medium")
    assert model.llm_type == "anthropic" and request["model"] == "claude-sonnet-5-5"
    assert request["extra_body"] == {"output_config": {"effort": "medium"}}
    assert "temperature" not in request and request["max_tokens"] == 64000 and request["stream"] is True


def test_gpt_oss_is_asked_to_think_less():
    assert team.build_model(Settings(provider="local", model="gpt-oss-20b-GGUF")).reasoning_effort == "low"
    assert team.build_model(Settings(provider="local", model="qwen3.8-27b")).reasoning_effort is None


def test_without_a_name_the_first_local_model_is_used(monkeypatch):
    class Models:
        def raise_for_status(self):
            pass

        def json(self):
            return {"data": [{"id": "first-model"}, {"id": "second-model"}]}

    monkeypatch.setattr(team.requests, "get", lambda *a, **k: Models())
    assert team.build_model(Settings(provider="local", model="")).model == "first-model"


def test_settings_come_from_the_environment(monkeypatch):
    monkeypatch.setenv("MODEL_PROVIDER", "local")
    monkeypatch.setenv("SERPAPI_API_KEY", " key ")
    settings = Settings.load()
    assert (settings.provider, settings.model, settings.serpapi_key) == ("local", "", "key")
    monkeypatch.setenv("MODEL_PROVIDER", "")                 # an empty line in .env
    assert Settings.load().model == "claude-sonnet-5-5"
    monkeypatch.setenv("MODEL_PROVIDER", "gpt")
    with pytest.raises(SystemExit, match="claude or local"):
        Settings.load()


def test_an_empty_answer_stops_the_run(monkeypatch):
    monkeypatch.setenv("ANTHROPIC_API_KEY", "not-a-real-key")
    people = team.Team(team.build_model(Settings()), "http://127.0.0.1:1/mcp", "key")
    monkeypatch.setattr(team, "Crew", lambda **k: type("C", (), {"kickoff": lambda s: type("O", (), {"raw": "  "})()})())
    with pytest.raises(RuntimeError, match="empty answer"):
        people.ask("analyst", "a task", "the analysis")


def test_only_the_researcher_can_search(monkeypatch):
    monkeypatch.setenv("ANTHROPIC_API_KEY", "not-a-real-key")
    people = team.Team(team.build_model(Settings()), "http://127.0.0.1:1/mcp", "key")
    assert [name for name, agent in people.agents.items() if agent.mcps] == ["researcher"]


@pytest.mark.parametrize("settings,retries,hint", [
    (Settings(), 2, False),
    (Settings(provider="local", model="qwen3.8-27b"), 0, True),
])
def test_a_local_model_that_runs_out_of_room_says_so_at_once(monkeypatch, settings, retries, hint):
    # Qwen3.8 27B used up its 40,960 tokens thinking about the strategy. Every new try would take as long and end the same way.
    monkeypatch.setenv("ANTHROPIC_API_KEY", "not-a-real-key")
    people = team.Team(team.build_model(settings), "http://127.0.0.1:1/mcp", "key")
    assert {agent.max_retry_limit for agent in people.agents.values()} == {retries}

    class Crew:
        def __init__(self, **rest):
            pass

        def kickoff(self):
            raise ValueError("The provider returned no content")

    monkeypatch.setattr(team, "Crew", Crew)
    with pytest.raises(RuntimeError, match="The strategist could not finish the strategy. The provider returned no content") as caught:
        people.ask("strategist", "a task", "the strategy")
    assert ("longer context" in str(caught.value)) is hint
