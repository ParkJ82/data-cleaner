from __future__ import annotations

from functools import lru_cache
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    sf_client_id: str = ""
    sf_client_secret: str = ""
    sf_redirect_uri: str = "http://localhost:8000/api/auth/callback"
    sf_login_url: str = "https://login.salesforce.com"

    encryption_key: str = ""
    session_secret: str = "change-me-in-production"

    ollama_base_url: str = "http://localhost:11434"
    ollama_text_model: str = "qwen2.5:7b-instruct-q4_K_M"
    ollama_vision_model: str = "llava:7b"

    database_url: str = "sqlite+aiosqlite:///./data/copilot.db"
    file_retention_hours: int = 24
    frontend_url: str = "http://localhost:3000"

    api_host: str = "0.0.0.0"
    api_port: int = 8000

    metadata_cache_ttl_seconds: int = 3600

    # Dev only: mock Salesforce + Ollama for frontend/UI testing
    dev_mock_mode: bool = False


@lru_cache
def get_settings() -> Settings:
    return Settings()
