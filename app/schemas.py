"""Pydantic models for request input and the structured AI output."""

from enum import Enum
from typing import List

from pydantic import BaseModel, Field


class Category(str, Enum):
    feature = "feature"
    fix = "fix"
    chore = "chore"
    breaking = "breaking"


class Risk(str, Enum):
    low = "low"
    medium = "medium"
    high = "high"


class PRInput(BaseModel):
    """What Zapier sends us for each pull request."""

    title: str = Field(..., description="PR title")
    body: str = Field("", description="PR description / body")
    author: str = Field("", description="GitHub username of the author")
    files: List[str] = Field(
        default_factory=list,
        description="Paths of changed files (not the full diff — keeps us under token limits)",
    )


class ReleaseAnalysis(BaseModel):
    """The structured verdict the LLM returns and we hand back to Zapier."""

    category: Category
    risk: Risk
    changelog: str = Field(..., description="One plain-English sentence a non-engineer understands")
    risk_reason: str = Field(..., description="One short sentence naming WHY the risk level was chosen")
