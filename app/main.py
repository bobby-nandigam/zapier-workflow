"""FastAPI service that Zapier calls once per pull request."""

import logging

from fastapi import Depends, FastAPI, Header, HTTPException, status

from .analyzer import analyze_pr
from .config import settings
from .schemas import PRInput, ReleaseAnalysis

logger = logging.getLogger("ai_release_radar")

app = FastAPI(
    title="AI Release Radar",
    version="1.0.0",
    description="Turns each GitHub pull request into a changelog line and a release-risk flag.",
)


def require_api_key(x_api_key: str = Header(default="")) -> None:
    """Simple shared-secret auth. Zapier sends X-API-Key on every call."""
    if not settings.service_api_key:
        # Fail closed: refuse to run unauthenticated if no key is configured.
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="SERVICE_API_KEY is not configured on the server.",
        )
    if x_api_key != settings.service_api_key:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or missing X-API-Key header.",
        )


@app.get("/health")
def health() -> dict:
    """Liveness probe. Reports which model provider is configured."""
    return {"status": "ok", "provider": settings.provider, "model": settings.model}


@app.post("/analyze-pr", response_model=ReleaseAnalysis, dependencies=[Depends(require_api_key)])
def analyze_pr_endpoint(pr: PRInput) -> ReleaseAnalysis:
    """Analyze one pull request. Returns category, risk, changelog, and risk_reason."""
    try:
        return analyze_pr(pr)
    except Exception as exc:  # model unreachable, bad output, etc.
        logger.exception("Analysis failed")
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=f"Model analysis failed: {exc}",
        )
