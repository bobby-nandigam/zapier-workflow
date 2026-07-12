"""The core: turn a pull request into a structured release verdict.

Uses any OpenAI-compatible endpoint (Ollama locally, or Groq's free API), so it
runs at zero cost. The response is forced to JSON and validated with Pydantic,
so a malformed reply never reaches Zapier.
"""

import json

from openai import OpenAI
from pydantic import ValidationError

from .config import settings
from .schemas import PRInput, ReleaseAnalysis

# One client for the process. base_url/api_key come from config (Ollama or Groq).
_client = OpenAI(base_url=settings.base_url, api_key=settings.api_key)

# The rubric lives in the system prompt so it stays stable across every request.
# The explicit risk rules are what turned inconsistent "AI opinions" into a
# deterministic, trustworthy signal.
SYSTEM_PROMPT = """You are a release-engineering assistant. You read a pull request and
classify it for a release dashboard. Be precise and consistent. Reply with ONLY a JSON
object, no prose, matching exactly these keys:
{"category": "...", "risk": "...", "changelog": "...", "risk_reason": "..."}

Rules for `category`:
- "breaking": changes a public API contract, removes a field, or requires a migration to deploy.
- "feature": adds new user-facing capability.
- "fix": corrects a bug.
- "chore": docs, tests, refactors, dependency bumps — no behavior change for users.

Rules for `risk` (apply the FIRST rule that matches):
- "high": touches database migrations, authentication/authorization, secrets/credentials,
  infrastructure/deploy config, or a public API contract.
- "medium": touches shared/core modules used across the codebase.
- "low": isolated changes, docs, or tests only.

`changelog`: one plain-English sentence a non-engineer understands. No jargon.
`risk_reason`: one short sentence naming the specific thing that set the risk level."""


def _build_user_message(pr: PRInput) -> str:
    files = "\n".join(f"- {f}" for f in pr.files) or "(no file list provided)"
    return (
        f"PR title: {pr.title}\n"
        f"Author: {pr.author or 'unknown'}\n"
        f"Description:\n{pr.body or '(empty)'}\n\n"
        f"Changed files:\n{files}"
    )


def analyze_pr(pr: PRInput) -> ReleaseAnalysis:
    """Call the model and return a validated ReleaseAnalysis.

    `response_format=json_object` forces syntactically valid JSON; Pydantic then
    enforces the schema (valid enum values, required fields). One retry covers
    the rare case a small local model drifts off-schema.
    """
    messages = [
        {"role": "system", "content": SYSTEM_PROMPT},
        {"role": "user", "content": _build_user_message(pr)},
    ]

    last_error: Exception | None = None
    for attempt in range(2):
        completion = _client.chat.completions.create(
            model=settings.model,
            messages=messages,
            response_format={"type": "json_object"},
            temperature=0,
        )
        raw = completion.choices[0].message.content or "{}"
        try:
            return ReleaseAnalysis.model_validate(json.loads(raw))
        except (ValidationError, json.JSONDecodeError) as exc:
            last_error = exc
            messages.append({"role": "assistant", "content": raw})
            messages.append({
                "role": "user",
                "content": "That was not valid. Return ONLY the JSON object with the four required keys.",
            })

    raise ValueError(f"Model did not return a valid ReleaseAnalysis: {last_error}")
