"""No test uses a real key, a real model or the internet."""
import os

import pytest

for name in ("ANTHROPIC_API_KEY", "ANTHROPIC_BASE_URL", "SERPAPI_API_KEY", "SEARCH_SERVER_KEY", "MODEL", "MODEL_PROVIDER"):
    os.environ.pop(name, None)

import market_agents.settings  # noqa: E402  reads .env, so the names above are cleared again below


@pytest.fixture(autouse=True)
def no_keys(monkeypatch):
    for name in ("ANTHROPIC_API_KEY", "ANTHROPIC_BASE_URL", "SERPAPI_API_KEY", "SEARCH_SERVER_KEY", "MODEL", "MODEL_PROVIDER"):
        monkeypatch.delenv(name, raising=False)
