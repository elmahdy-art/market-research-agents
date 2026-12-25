"""The model, and the four agents that share it."""
import requests
from crewai import LLM, Agent, Crew, Process, Task
from crewai.llms.providers.anthropic.completion import AnthropicCompletion
from crewai.mcp import MCPServerHTTP

from .prompts import ROLES


class ClaudeWithEffort(AnthropicCompletion):
    """Claude with a set amount of thinking. CrewAI has no setting for it, and the Anthropic library it uses is
    older than the field, so the field is added to the body of every request."""

    effort: str = "medium"

    def _prepare_completion_params(self, *args, **kwargs):
        request = super()._prepare_completion_params(*args, **kwargs)
        request["extra_body"] = {"output_config": {"effort": self.effort}}
        return request


def build_model(settings):
    if settings.provider == "claude":
        # No temperature, because Claude Sonnet 5.5 refuses one. Streamed, because answers this long time out otherwise.
        return ClaudeWithEffort(model=settings.model, effort=settings.effort, max_tokens=64000, stream=True)
    model = settings.model or first_local_model(settings)
    # gpt-oss thinks as hard as it can unless a request says otherwise, and then one run takes 20 minutes.
    thinking = {"reasoning_effort": "low"} if "gpt-oss" in model.lower() else {}
    return LLM(model=model, provider="openai", base_url=settings.local_url, api_key=settings.local_key,
               temperature=0.2, stream=True, **thinking)


def first_local_model(settings):
    answer = requests.get(f"{settings.local_url}/models", timeout=10,
                          headers={"Authorization": f"Bearer {settings.local_key}"})
    answer.raise_for_status()
    return answer.json()["data"][0]["id"]


class Team:
    def __init__(self, model, server_url, server_key, loud=False):
        self.model = model
        self.local = not isinstance(model, ClaudeWithEffort)
        self.loud = loud
        self.tokens = []
        search_server = MCPServerHTTP(url=server_url, headers={"Authorization": f"Bearer {server_key}"},
                                      cache_tools_list=True)
        self.agents = {
            name: Agent(**words, llm=model, verbose=loud, allow_delegation=False, max_iter=40,
                        respect_context_window=False,        # stop, rather than quietly shorten what an agent has read
                        max_retry_limit=0 if self.local else 2,        # a local model fails the same way again, slowly
                        mcps=[search_server] if name == "researcher" else None)
            for name, words in ROLES.items()
        }

    def ask(self, name, task, answer):
        """One agent, one task. answer says in a few words what should come back."""
        agent = self.agents[name]
        before = self.model.get_token_usage_summary()
        crew = Crew(agents=[agent], tasks=[Task(description=task, expected_output=answer, agent=agent)],
                    process=Process.sequential, verbose=self.loud)
        try:
            text = (crew.kickoff().raw or "").strip()
        except Exception as problem:
            hint = " It may have run out of room. Load the model with a longer context, or take one that thinks less." if self.local else ""
            raise RuntimeError(f"The {name} could not finish {answer}. {problem}.{hint}") from problem
        used = self.model.get_token_usage_summary().delta_since(before)
        self.tokens.append({"step": answer, "in": used.prompt_tokens, "out": used.completion_tokens})
        if not text:
            raise RuntimeError(f"The {name} sent back an empty answer. Nothing was written for: {answer}")
        return text
