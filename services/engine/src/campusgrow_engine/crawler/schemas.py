from __future__ import annotations

from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, Field

TargetType = Literal["job", "competition"]
AdapterType = Literal["search_api", "json_api", "rss", "html_scraper", "playwright", "manual"]
CompetitionCategory = Literal[
    "teknologi",
    "bisnis",
    "riset_kti",
    "desain_media",
    "sains_teknik",
    "sosial_humaniora",
    "umum",
]
TeamMode = Literal["individual", "team", "both"]
WorkMode = Literal["onsite", "remote", "hybrid"]
JobKind = Literal["job", "internship"]
SeenDecision = Literal[
    "pending",
    "accepted",
    "needs_review",
    "rejected_expired",
    "rejected_ineligible",
    "rejected_not_opportunity",
    "fetch_failed",
]


class CrawlSourceConfig(BaseModel):
    id: int | None = None
    slug: str
    name: str
    target_type: TargetType
    adapter_type: AdapterType
    base_url: str | None = None
    is_enabled: bool = True


class DiscoveredCandidate(BaseModel):
    url: str
    canonical_url: str
    url_hash: str
    target_type: TargetType
    source_slug: str
    source_id: int | None = None
    platform_origin: str
    title_hint: str | None = None
    snippet_hint: str | None = None
    discovered_keyword: str | None = None
    external_id: str | None = None
    raw_item: dict[str, Any] | None = None


class FetchedDocument(BaseModel):
    url: str
    canonical_url: str
    final_url: str | None = None
    status_code: int | None = None
    content_type: str | None = None
    title: str | None = None
    text: str = ""
    json_ld_objects: list[dict[str, Any]] = Field(default_factory=list)
    poster_url: str | None = None
    registration_links: list[str] = Field(default_factory=list)
    guidebook_links: list[str] = Field(default_factory=list)
    blocked_reason: str | None = None
    error: str | None = None

    @property
    def ok(self) -> bool:
        return self.blocked_reason is None and self.error is None and bool(self.text.strip())


class CompetitionExtraction(BaseModel):
    is_competition: bool = False
    title: str = ""
    organizer: str | None = None
    category: CompetitionCategory = "umum"
    team_mode: TeamMode | None = None
    tags: list[str] = Field(default_factory=list)
    fee_text: str | None = None
    prize_text: str | None = None
    eligibility: str | None = None
    eligibility_quote: str | None = None
    campus_eligible: bool = False
    opens_at: datetime | None = None
    deadline_at: datetime | None = None
    registration_url: str | None = None
    guidebook_url: str | None = None
    poster_url: str | None = None
    ai_confidence: float = Field(default=0.0, ge=0.0, le=1.0)
    summary_content: str = ""


class JobExtraction(BaseModel):
    is_job: bool = False
    platform_origin: str = "web"
    kind: JobKind = "job"
    external_id: str | None = None
    title: str = ""
    company: str = ""
    location: str | None = None
    work_mode: WorkMode | None = None
    tags: list[str] = Field(default_factory=list)
    application_url: str = ""
    posted_at: datetime | None = None
    valid_until: datetime | None = None
    summary_content: str = ""


class GateDecision(BaseModel):
    competition_status: Literal["published", "draft", "rejected"]
    seen_decision: SeenDecision
    reason: str
    queue_wa_broadcast: bool = False


class CrawlFailureItem(BaseModel):
    source: str
    url: str
    stage: Literal["discover", "fetch", "extract"]
    reason: str


class CrawlRunSummary(BaseModel):
    sources_processed: int = 0
    discovered: int = 0
    skipped_seen: int = 0
    fetch_failed: int = 0
    jobs_upserted: int = 0
    competitions_published: int = 0
    competitions_draft: int = 0
    competitions_rejected: int = 0
    wa_queued: int = 0
    errors: list[str] = Field(default_factory=list)
    failed_items: list[CrawlFailureItem] = Field(default_factory=list)
