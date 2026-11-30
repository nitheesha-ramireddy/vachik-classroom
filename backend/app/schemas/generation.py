from pydantic import BaseModel, Field


class GenerateRequest(BaseModel):
    voice: str | None = Field(default=None, max_length=64)


class GenerationResponse(BaseModel):
    lesson_id: str
    status: str
    message: str
    audio_url: str | None = None
    download_url: str | None = None
    duration_seconds: float | None = None
    language: str | None = None
    voice: str | None = None


class LanguageInfo(BaseModel):
    code: str
    name: str
    voices: list[str]


class LanguagesResponse(BaseModel):
    items: list[LanguageInfo]
    default_model_id: str
    provider: str
    provider_available: bool
    provider_message: str | None = None
