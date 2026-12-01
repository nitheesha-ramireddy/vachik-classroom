from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    app_name: str = "Vachik Classroom API"
    app_env: str = "development"
    debug: bool = False
    database_url: str = "sqlite:///./data/vachik_classroom.db"
    storage_dir: str = "./storage"
    audio_dir: str = "./storage/audio"
    upload_dir: str = "./storage/uploads"
    max_text_length: int = 5000
    max_upload_size_mb: int = 10

    tts_provider: str = "vachik-spanda"
    vachik_model_id: str = "viswamaicoe/vachik-spanda-telugu-callcentre-5M"
    vachik_cache_dir: str | None = None
    vachik_device: str = "cpu"
    hf_token: str | None = None

    cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173"

    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]

    @property
    def storage_path(self) -> Path:
        return Path(self.storage_dir)

    @property
    def audio_path(self) -> Path:
        return Path(self.audio_dir)

    @property
    def upload_path(self) -> Path:
        return Path(self.upload_dir)

    @property
    def max_upload_size_bytes(self) -> int:
        return self.max_upload_size_mb * 1024 * 1024


@lru_cache
def get_settings() -> Settings:
    return Settings()


def reset_settings_cache() -> None:
    get_settings.cache_clear()
