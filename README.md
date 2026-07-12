# AI Release Radar

A small release-engineering tool. **Every pull request → a plain-English changelog line + an automated release-risk flag**, posted to your team channel.

- **Backend:** FastAPI service with API-key auth (`app/`)
- **AI:** Claude turns the PR into strict, schema-validated JSON (`category`, `risk`, `changelog`, `risk_reason`)
- **Trigger + delivery:** a Zapier Zap fires on each new GitHub PR, calls this service, and posts the result to Slack/Discord/email
- **CI:** GitHub Actions runs the test suite on every push (`.github/workflows/ci.yml`)

```
GitHub PR ──▶ Zapier (trigger) ──▶ POST /analyze-pr (this service) ──▶ Claude
                                              │
                                              ▼
                                     Zapier ──▶ Slack #releases
```

---

## 0. Pick a free model provider

This runs on **any OpenAI-compatible endpoint** — no paid API needed. Choose one:

- **Ollama (local, $0, no key)** — install from https://ollama.com, then `ollama pull llama3:8b`. Set `PROVIDER=ollama`.
- **Groq (free hosted key)** — grab a key at https://console.groq.com. Set `PROVIDER=groq` and `GROQ_API_KEY=...`.

## 1. Run it locally

```bash
cd ai-release-radar
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt

cp .env.example .env          # then edit: SERVICE_API_KEY + your provider
export $(grep -v '^#' .env | xargs)   # load .env into the shell

uvicorn app.main:app --reload
```

Open http://127.0.0.1:8000/docs for the interactive API docs.

### Try it

```bash
curl -s http://127.0.0.1:8000/analyze-pr \
  -H "X-API-Key: $SERVICE_API_KEY" \
  -H "content-type: application/json" \
  -d '{
        "title": "Add password reset endpoint",
        "body": "Adds POST /auth/reset with a new tokens migration.",
        "author": "bobby",
        "files": ["app/auth/reset.py", "migrations/0007_reset_tokens.sql"]
      }'
```

Expected shape:

```json
{
  "category": "feature",
  "risk": "high",
  "changelog": "Users can now reset their password through a new endpoint.",
  "risk_reason": "Touches authentication and adds a database migration."
}
```

## 2. Run the tests

```bash
pytest -q
```

The tests mock the model call, so they pass **without** any provider running — the same way CI does.

## 3. Deploy (so Zapier can reach it)

Zapier needs a public URL. Any of these work; pick one:

- **Fastest for a demo:** run locally + `ngrok http 8000` → use the `https://…ngrok…` URL.
- **Free hosting:** push to GitHub, then deploy on **Render** or **Railway** (both detect the `Dockerfile`). For hosted deploys use `PROVIDER=groq` + `GROQ_API_KEY` (a local Ollama isn't reachable from the cloud). Set `SERVICE_API_KEY` too.
- **Azure** (matches your stack): `az containerapp up` from this folder, with the env vars set.

## 4. Wire up Zapier

1. Create a Zap → **Trigger: GitHub → "New Pull Request"** → connect your account → pick your repo (e.g. `lumintora/lumintora-backend`). Test the trigger so Zapier pulls a sample PR.
2. **Action: Webhooks by Zapier → "POST"**
   - **URL:** `https://<your-deployed-url>/analyze-pr`
   - **Payload Type:** `json`
   - **Data:** map the GitHub fields →
     - `title` → PR Title
     - `body` → PR Body
     - `author` → PR User Login
     - `files` → (optional) changed-file list
   - **Headers:** `X-API-Key` → your `SERVICE_API_KEY`
3. **Action: Slack → "Send Channel Message"** (or Discord / Email by Zapier). Post to `#releases` and map in the webhook response fields: `category`, `risk`, `changelog`, `risk_reason`. Example message:
   > `[{{risk}} risk · {{category}}]` {{changelog}}
   > _why:_ {{risk_reason}}
4. Turn the Zap on. Open a test PR → watch the card land in Slack. **Screenshot the Zap editor + the Slack message** — that's your application artifact.

---

## Design notes (the "what I iterated on" story)

- **Strict JSON, validated.** The reply is forced to JSON and validated with Pydantic (`app/schemas.py`), with a one-shot retry if a small local model drifts off-schema — so the Slack step never breaks on malformed output.
- **A rubric, not a vibe.** Risk levels were inconsistent until the prompt (`app/analyzer.py`) encoded explicit rules — migrations / auth / infra / API contracts = `high`. That turned a vague AI opinion into a deterministic, trustworthy signal.
- **File paths, not full diffs.** We send changed-file *paths* plus the PR description, which keeps requests cheap and under token limits even for large PRs.
- **Fail-closed auth.** The endpoint refuses to run without `SERVICE_API_KEY` configured, and rejects any call missing the matching header.
- **Provider-agnostic, zero cost.** Any OpenAI-compatible endpoint works. `PROVIDER`/`MODEL` are env-configurable — local `llama3:8b` for $0, or free hosted `llama-3.3-70b-versatile` on Groq for higher quality.
