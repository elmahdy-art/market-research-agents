"""What you can change without touching the code. It all comes from .env or the environment."""
import os
from dataclasses import dataclass

from dotenv import find_dotenv, load_dotenv

load_dotenv(find_dotenv(usecwd=True))

# CrewAI reports usage to its makers and offers to keep a record of each run online.
# Both stay off here unless you turn them on yourself.
os.environ.setdefault("CREWAI_DISABLE_TELEMETRY", "true")
os.environ.setdefault("CREWAI_TRACING_ENABLED", "false")


def read(name, default=""):
    """One setting. An empty line in .env counts as not set."""
    return os.environ.get(name, "").strip() or default


@dataclass
class Settings:
    provider: str = "claude"
    model: str = "claude-sonnet-5-5"
    effort: str = "medium"
    local_url: str = "http://127.0.0.1:1234/v1"
    local_key: str = "local"
    serpapi_key: str = ""
    server_key: str = ""
    server_host: str = "127.0.0.1"
    server_port: int = 8000

    @classmethod
    def load(cls):
        provider = read("MODEL_PROVIDER", cls.provider).lower()
        if provider not in ("claude", "local"):
            raise SystemExit(f"MODEL_PROVIDER has to be claude or local, not {provider}.")
        return cls(
            provider=provider,
            model=read("MODEL", cls.model if provider == "claude" else ""),
            effort=read("CLAUDE_EFFORT", cls.effort).lower(),
            local_url=read("LOCAL_MODEL_URL", cls.local_url),
            local_key=read("LOCAL_MODEL_KEY", cls.local_key),
            serpapi_key=read("SERPAPI_API_KEY"),
            server_key=read("SEARCH_SERVER_KEY"),
            server_host=read("SEARCH_SERVER_HOST", cls.server_host),
            server_port=int(read("SEARCH_SERVER_PORT", str(cls.server_port))),
        )
