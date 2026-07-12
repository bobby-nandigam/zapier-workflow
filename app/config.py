"""Runtime configuration, loaded from environment variables.

Provider-agnostic: works with any OpenAI-compatible endpoint. Two free options
are supported out of the box:

  PROVIDER=ollama  -> fully local, no API key, no cost (needs Ollama running)
  PROVIDER=groq    -> free hosted API key from https://console.groq.com
"""

import os

# Which backend to use: "ollama" (local, free) or "groq" (free hosted key).
PROVIDER = os.environ.get("PROVIDER", "ollama").lower()

# Per-provider defaults. Any of these can be overridden by env vars.
_DEFAULTS = {
    "ollama": {
        "base_url": "http://localhost:11434/v1",
        "api_key": "ollama",  # Ollama ignores the key, but the SDK needs a non-empty string.
        "model": "llama3.2:3b",
    },
    "groq": {
        "base_url": "https://api.groq.com/openai/v1",
        "api_key": os.environ.get("GROQ_API_KEY", ""),
        "model": "llama-3.3-70b-versatile",
    },
}


class Settings:
    provider: str = PROVIDER
    base_url: str = os.environ.get("LLM_BASE_URL", _DEFAULTS[PROVIDER]["base_url"])
    api_key: str = os.environ.get("LLM_API_KEY", _DEFAULTS[PROVIDER]["api_key"])
    model: str = os.environ.get("MODEL", _DEFAULTS[PROVIDER]["model"])

    # Shared secret Zapier must send in the X-API-Key header. Protects the endpoint
    # so random traffic can't hit your model.
    service_api_key: str = os.environ.get("SERVICE_API_KEY", "")


settings = Settings()
