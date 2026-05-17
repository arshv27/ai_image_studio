"""Application configuration loaded from environment."""
from __future__ import annotations

from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    gemini_api_key: str = ""
    groq_api_key: str = ""
    hf_api_key: str = ""
    fal_key: str = ""

    host: str = "0.0.0.0"
    port: int = 8000
    debug: bool = True

    storage_dir: Path = Path(__file__).resolve().parent.parent / "storage"
    public_base_url: str = ""

    max_edge: int = 1536
    inpaint_size: int = 1024

    cors_origins: list[str] = [
        "http://localhost:3000",
        "http://127.0.0.1:3000",
    ]

    flux_model: str = "black-forest-labs/FLUX.1-schnell"
    sam_weights: str = "mobile_sam.pt"


@lru_cache
def get_settings() -> Settings:
    settings = Settings()
    settings.storage_dir.mkdir(parents=True, exist_ok=True)
    return settings
