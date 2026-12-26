"""Validated contracts for model responses and durable run artifacts."""

from datetime import UTC, datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


def utc_now() -> str:
    return datetime.now(UTC).isoformat()


class StrictModel(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Evidence(StrictModel):
    source_url: str
    quote: str = Field(description="Short verbatim supporting excerpt from this source")


class Contact(StrictModel):
    email: str
    evidence: Evidence


class Leader(StrictModel):
    name: str
    role: str
    linkedin_url: str | None
    evidence: Evidence


class Intelligence(StrictModel):
    company_overview: str | None = Field(description="Exactly two concise sentences, or null")
    target_audience: str | None
    contact_points: list[Contact]
    key_people: list[Leader]
    overview_evidence: list[Evidence]
    audience_evidence: list[Evidence]
    data_confidence_score: float = Field(ge=0, le=1)


class PageRecord(StrictModel):
    url: str
    title: str = ""
    text: str = ""
    links: list[str] = Field(default_factory=list)
    status: Literal["ok", "blocked", "failed", "skipped"] = "ok"
    http_status: int | None = None
    error: str | None = None
    retrieved_at: str = Field(default_factory=utc_now)
    raw_html_chars: int = 0


class Usage(StrictModel):
    input_tokens: int = 0
    output_tokens: int = 0
    requests: int = 0
    estimated_cost_usd: float | None = None
    cost_basis: str = "Prices not configured"


class DomainResult(StrictModel):
    domain: str
    status: Literal["success", "partial", "failed", "crawled"]
    intelligence: Intelligence | None = None
    pages: list[PageRecord] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)
    usage: Usage = Field(default_factory=Usage)
    context_tokens: int = 0
    duration_seconds: float = 0


class RunOutput(StrictModel):
    schema_version: str = "1.0"
    created_at: str = Field(default_factory=utc_now)
    provider: str
    model: str
    mode: Literal["enrich", "crawl"]
    results: list[DomainResult] = Field(default_factory=list)
