from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Connection settings, read from RUMOR_* environment variables."""

    model_config = SettingsConfigDict(env_prefix="RUMOR_")

    llm_base_url: str = "http://localhost:8080/v1"
    llm_api_key: str = "not-needed"
    llm_model: str = "local"
    llm_timeout: float = 600.0
