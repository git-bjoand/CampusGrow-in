from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

_ENGINE_ROOT = Path(__file__).resolve().parents[2]
_REPO_ROOT = Path(__file__).resolve().parents[4]


class EngineSettings(BaseSettings):
    database_url: str = "postgresql://postgres:postgres@localhost:5432/campusgrow"
    db_lock_timeout_ms: int = 5000
    db_statement_timeout_ms: int = 30000

    campus_name: str = "Nama Kampus"
    campus_aliases: str = ""
    app_timezone: str = "Asia/Jakarta"

    llm_enabled: bool = False
    llm_base_url: str | None = None
    llm_api_key: str | None = None
    llm_model: str | None = None
    llm_timeout_seconds: int = 45

    embedding_enabled: bool = False
    embedding_base_url: str | None = None
    embedding_api_key: str | None = None
    embedding_model: str | None = None
    embedding_dim: int = 768

    search_api_provider: str = "ddg_free"
    search_api_key: str | None = None
    jobs_api_key: str | None = None
    auto_publish_threshold: float = 0.85

    crawl_max_urls_per_source: int = 30
    crawl_request_timeout_s: int = 20
    crawl_domain_delay_s: float = 0.8
    crawl_user_agent: str = (
        "CampusGrowBot/0.1 (+https://github.com/git-bjoand/CampusGrow-in)"
    )
    keywords_config_path: Path = _ENGINE_ROOT / "config" / "keywords.yaml"

    playwright_enabled: bool = True
    playwright_headless: bool = True
    playwright_timeout_ms: int = 25000
    playwright_storage_state_dir: Path = Path(".playwright-cookies")
    linkedin_storage_state: Path | None = None
    jobstreet_storage_state: Path | None = None
    wellfound_storage_state: Path | None = None
    instagram_storage_state: Path | None = None

    wa_delivery_mode: str = "manual"
    wa_require_approval: bool = False
    wa_group_id: str = ""

    model_config = SettingsConfigDict(env_file=(_REPO_ROOT / ".env", ".env"), extra="ignore")

    def storage_state_path_for(self, platform: str) -> Path | None:
        key = platform.strip().lower()
        overrides = {
            "linkedin": self.linkedin_storage_state,
            "jobstreet": self.jobstreet_storage_state,
            "wellfound": self.wellfound_storage_state,
            "instagram": self.instagram_storage_state,
        }
        if key not in overrides:
            return None
        return overrides[key] or (self.playwright_storage_state_dir / f"{key}.json")

    @property
    def campus_alias_list(self) -> list[str]:
        aliases = [item.strip() for item in self.campus_aliases.split(",") if item.strip()]
        if self.campus_name.strip():
            aliases.insert(0, self.campus_name.strip())
        return list(dict.fromkeys(aliases))


settings = EngineSettings()
