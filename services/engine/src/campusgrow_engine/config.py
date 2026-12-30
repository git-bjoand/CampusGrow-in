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

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")


settings = EngineSettings()
