from __future__ import annotations

from functools import lru_cache
from pathlib import Path

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

from backend.core.versioning import PARSER_VERSION
from backend.storage.layout import StorageLayout


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        env_prefix="RESUME_",
        extra="ignore",
    )

    app_name: str = "Resume Structure Reconstruction Engine"
    environment: str = "development"
    api_prefix: str = "/api"
    debug: bool = False
    parser_version: str = PARSER_VERSION
    storage_root: Path = Field(default_factory=lambda: Path.home() / "resume-artifact-store")
    artifact_retention_days: int = 7
    background_job_limit: int = 4

    def storage_layout(self) -> StorageLayout:
        return StorageLayout(root=self.storage_root)


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings()
