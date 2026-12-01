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
    max_text_length: int = 20000
    max_extracted_text_length: int = 50000
    max_upload_size_mb: int = 10  # legacy/fallback
    max_upload_txt_bytes: int = 100 * 1024
    max_upload_docx_bytes: int = 5 * 1024 * 1024
    max_upload_pdf_bytes: int = 10 * 1024 * 1024
    max_upload_pptx_bytes: int = 10 * 1024 * 1024
    tts_max_chunk_chars: int = 1200
    tts_max_chunks: int = 40
    tts_frame_safety_margin: int = 200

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
        return max(self.upload_limits_by_ext().values())

    def upload_limits_by_ext(self) -> dict[str, int]:
        return {
            ".txt": self.max_upload_txt_bytes,
            ".docx": self.max_upload_docx_bytes,
            ".pdf": self.max_upload_pdf_bytes,
            ".pptx": self.max_upload_pptx_bytes,
        }

    def max_upload_size_for_ext(self, ext: str) -> int | None:
        return self.upload_limits_by_ext().get(ext.lower())


@lru_cache
def get_settings() -> Settings:
    return Settings()


def reset_settings_cache() -> None:
    get_settings.cache_clear()
