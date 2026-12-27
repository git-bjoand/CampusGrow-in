"""Models for competition discovery and review."""

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field

from campusgrow_engine.crawler.policy import sha256_hex

Category = Literal[
    "teknologi",
    "bisnis",
    "riset_kti",
    "desain_media",
    "sains_teknik",
    "sosial_humaniora",
    "umum",
]
TeamMode = Literal["individual", "team", "both"]
Decision = Literal[
    "accepted",
    "needs_review",
    "rejected_expired",
    "rejected_ineligible",
    "rejected_not_opportunity",
]


class CompetitionExtraction(BaseModel):
    is_competition: bool = False
    title: str = ""
    organizer: str | None = None
    category: Category = "umum"
    team_mode: TeamMode | None = None
    tags: list[str] = Field(default_factory=list)
    fee_text: str | None = None
    prize_text: str | None = None
    eligibility: str | None = None
    eligibility_quote: str | None = None
    campus_eligible: bool = False
    ai_confidence: float = 0.0
    registration_url: str | None = None
    poster_url: str | None = None
    guidebook_url: str | None = None
    opens_at: str | None = None
    deadline_at: str | None = None
    summary: str | None = None
    ai_reasoning: str | None = None


class CompetitionCandidate(BaseModel):
    source_id: int | None = None
    source_url: str
    registration_url: str | None = None
    title: str
    organizer: str | None = None
    category: Category = "umum"
    team_mode: TeamMode | None = None
    tags: list[str] = Field(default_factory=list)
    fee_text: str | None = None
    prize_text: str | None = None
    content: str
    eligibility: str | None = None
    eligibility_quote: str | None = None
    campus_eligible: bool = False
    ai_confidence: float = 0.0
    discovered_keyword: str | None = None
    poster_url: str | None = None
    guidebook_url: str | None = None
    opens_at: datetime | None = None
    deadline_at: datetime | None = None
    content_hash: str = ""
    followup_urls: list[str] = Field(default_factory=list)
    ai_reasoning: str | None = None

    def model_post_init(self, __context) -> None:
        if not self.content_hash:
            self.content_hash = sha256_hex(
                f"{self.title}\n{self.content}\n{self.eligibility or ''}"
            )


class CompetitionGateResult(BaseModel):
    decision: Decision
    competition_status: Literal["published", "draft"] | None = None
    should_save_competition: bool = False
    should_queue_wa: bool = False
    rejection_reason: str | None = None
    adjusted_confidence: float = 0.0
    rendered_wa_message: str | None = None
    candidate: CompetitionCandidate | None = None
    ai_reasoning: str | None = None


class CompetitionCrawlSummary(BaseModel):
    mode: str
    fetched: int = 0
    published: int = 0
    draft: int = 0
    rejected: int = 0
    skipped_seen: int = 0
    failed: int = 0
    wa_queued: int = 0
    status: Literal["ok", "partial_error", "failed"] = "ok"
    error: str | None = None
    sample_titles: list[str] = Field(default_factory=list)
