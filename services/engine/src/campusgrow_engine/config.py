from pydantic_settings import BaseSettings, SettingsConfigDict


class EngineSettings(BaseSettings):
    database_url: str = "postgresql://postgres:postgres@localhost:5432/campusgrow"
    db_lock_timeout_ms: int = 5000
    db_statement_timeout_ms: int = 30000
    llm_enabled: bool = False
    llm_base_url: str | None = None
    llm_api_key: str | None = None
    llm_model: str | None = None
    embedding_enabled: bool = False
    embedding_base_url: str | None = None
    embedding_api_key: str | None = None
    embedding_model: str | None = None
    embedding_dim: int = 768
    search_api_provider: str = "ddg_free"
    wa_delivery_mode: str = "manual"
    campus_name: str = ""
    campus_aliases: str = ""
    app_timezone: str = "Asia/Jakarta"
    search_api_key: str | None = None
    jobs_api_key: str | None = None
    auto_publish_threshold: float = 0.85
    wa_require_approval: bool = False
    wa_group_id: str | None = None
    crawler_http_timeout_seconds: float = 15.0
    crawler_user_agent: str = "CampusGrowIn-Crawler/0.1 (+https://campusgrow.local)"

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")


settings = EngineSettings()
