"""Pydantic models for the jobs crawler."""

from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, Field

from campusgrow_engine.crawler.policy import sha256_hex


class JobCandidate(BaseModel):
    """Represents a job parsed from an external source before DB insertion."""

    external_id: str | None = None
    platform_origin: str
    kind: Literal["job", "internship"] = "job"
    source_url: str
    application_url: str
    title: str
    company: str
    location: str | None = None
    work_mode: Literal["onsite", "remote", "hybrid"] | None = None
    tags: list[str] = Field(default_factory=list)
    content: str
    posted_at: datetime | None = None
    valid_until: datetime
    content_hash: str = ""

    def model_post_init(self, __context) -> None:
        if not self.content_hash:
            self.content_hash = sha256_hex(f"{self.title}\n{self.company}\n{self.content}")


class SourceSpec(BaseModel):
    """Represents a crawl_sources row for use in the crawler."""

    id: int | None = None
    slug: str
    name: str
    adapter_type: Literal["json_api", "rss", "html_scraper", "search_api", "manual"] = "json_api"
    base_url: str
    run_mode: Literal["one_shot", "scheduled_discovery", "scheduled_static_update"] = "one_shot"
    target_type: Literal["job", "competition"] = "job"
    is_enabled: bool = True
    schedule_cron: str | None = None
    config_json: dict[str, Any] = Field(default_factory=dict)


class CrawlSummary(BaseModel):
    """Summary of a crawl run for a single source."""

    source_slug: str
    fetched: int = 0
    skipped_seen: int = 0
    inserted_or_updated: int = 0
    failed: int = 0
    status: Literal["ok", "partial_error", "failed", "locked"] = "ok"
    error: str | None = None
    sample_titles: list[str] = Field(default_factory=list)
    skipped_unchanged: int = 0
    dry_run: bool = False


DEFAULT_JOB_SOURCES: tuple[SourceSpec, ...] = (
    SourceSpec(
        slug="remotive",
        name="Remotive",
        adapter_type="json_api",
        base_url="https://remotive.com/api/remote-jobs",
    ),
    SourceSpec(
        slug="remoteok",
        name="RemoteOK",
        adapter_type="json_api",
        base_url="https://remoteok.com/api",
    ),
    SourceSpec(
        slug="weworkremotely",
        name="We Work Remotely",
        adapter_type="rss",
        base_url="https://weworkremotely.com/remote-jobs.rss",
    ),
    SourceSpec(
        slug="kalibrr",
        name="Kalibrr Indonesia",
        adapter_type="json_api",
        base_url="https://www.kalibrr.com/kjs/job_board/search?limit=50&offset=0&country=Indonesia",
    ),
    SourceSpec(
        slug="karirhub",
        name="Karirhub Kemnaker",
        adapter_type="json_api",
        base_url="https://api.kemnaker.go.id/karirhub/catalogue/v1/industrial-vacancies?limit=50",
    ),
    SourceSpec(
        slug="dealls",
        name="Dealls Indonesia",
        adapter_type="json_api",
        base_url="https://api.sejutacita.id/v1/explore-job/job?page=1&limit=50",
    ),
)

DEFAULT_PLAYWRIGHT_SOURCES: tuple[SourceSpec, ...] = (
    SourceSpec(
        slug="jobstreet",
        name="JobStreet",
        adapter_type="html_scraper",
        base_url="https://id.jobstreet.com/id/jobs?sortmode=ListedDate",
        is_enabled=False,
        config_json={"limit": 10, "max_pages": 2, "max_steps": 3},
    ),
    SourceSpec(
        slug="glints",
        name="Glints",
        adapter_type="html_scraper",
        base_url="https://glints.com/id/opportunities/jobs/explore?country=ID&locationName=All+Cities%2FProvinces",
        is_enabled=False,
        config_json={"limit": 10, "max_pages": 2, "max_steps": 3},
    ),
    SourceSpec(
        slug="kitalulus",
        name="KitaLulus",
        adapter_type="html_scraper",
        base_url="https://www.kitalulus.com/lowongan",
        is_enabled=False,
        config_json={"limit": 10, "max_pages": 2, "max_steps": 3},
    ),
    SourceSpec(
        slug="linkedin",
        name="LinkedIn",
        adapter_type="html_scraper",
        base_url="https://www.linkedin.com/jobs/search/?location=Indonesia",
        is_enabled=False,
        config_json={"requires_cookies": True, "limit": 10, "max_pages": 2, "max_steps": 3},
    ),
    SourceSpec(
        slug="wellfound",
        name="Wellfound",
        target_type="job",
        adapter_type="html_scraper",
        base_url="https://wellfound.com/jobs",
        is_enabled=False,
        run_mode="one_shot",
        config_json={"requires_cookies": True, "limit": 10, "max_pages": 2, "max_steps": 3},
    ),
    SourceSpec(
        slug="bing-competitions",
        name="Bing Competitions",
        target_type="competition",
        adapter_type="search_api",
        base_url="https://www.bing.com/",
        config_json={
            "engine": "bing",
            "freshness": "week",
            "max_pages": 2,
            "limit": 5,
            "max_steps": 4,
        },
    ),
)

ALL_DEFAULT_SOURCES = DEFAULT_JOB_SOURCES + DEFAULT_PLAYWRIGHT_SOURCES
