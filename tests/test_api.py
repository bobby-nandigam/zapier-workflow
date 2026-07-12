"""API tests. The model call is mocked so CI runs without an Anthropic key."""

import os

# Set deterministically (overriding any shell values) BEFORE importing the app,
# because app.config reads these at import time. The model call itself is mocked,
# so no real provider is contacted.
os.environ["SERVICE_API_KEY"] = "test-secret"
os.environ["PROVIDER"] = "ollama"

from fastapi.testclient import TestClient  # noqa: E402

from app import main  # noqa: E402
from app.schemas import Category, ReleaseAnalysis, Risk  # noqa: E402

client = TestClient(main.app)

SAMPLE_PR = {
    "title": "Add password reset endpoint",
    "body": "Adds POST /auth/reset. Touches the auth service and a new DB migration.",
    "author": "bobby",
    "files": ["app/auth/reset.py", "migrations/0007_reset_tokens.sql"],
}


def _fake_analysis(_pr):
    return ReleaseAnalysis(
        category=Category.feature,
        risk=Risk.high,
        changelog="Users can now reset their password via a new endpoint.",
        risk_reason="Touches authentication and adds a database migration.",
    )


def test_health():
    resp = client.get("/health")
    assert resp.status_code == 200
    assert resp.json()["status"] == "ok"


def test_analyze_requires_api_key():
    resp = client.post("/analyze-pr", json=SAMPLE_PR)  # no X-API-Key
    assert resp.status_code == 401


def test_analyze_returns_structured_verdict(monkeypatch):
    monkeypatch.setattr(main, "analyze_pr", _fake_analysis)
    resp = client.post(
        "/analyze-pr",
        json=SAMPLE_PR,
        headers={"X-API-Key": "test-secret"},
    )
    assert resp.status_code == 200
    body = resp.json()
    assert body["category"] == "feature"
    assert body["risk"] == "high"
    assert "reset" in body["changelog"].lower()


def test_rejects_malformed_payload():
    resp = client.post("/analyze-pr", json={"body": "no title"}, headers={"X-API-Key": "test-secret"})
    assert resp.status_code == 422  # FastAPI validation: title is required
