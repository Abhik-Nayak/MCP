from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Server config, read from env vars prefixed DAYLOCK_ (e.g. DAYLOCK_API_URL)."""

    model_config = SettingsConfigDict(env_prefix="DAYLOCK_")

    api_url: str = "http://localhost:8000"
    timeout_seconds: float = 10.0