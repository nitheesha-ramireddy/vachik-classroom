from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


class LessonCreate(BaseModel):
    title: str = Field(min_length=1, max_length=200)
    content: str = Field(min_length=1, max_length=20000)
    language: str = Field(min_length=1, max_length=32)
    voice: str | None = Field(default=None, max_length=64)


class LessonUpdate(BaseModel):
    title: str | None = Field(default=None, min_length=1, max_length=200)
    content: str | None = Field(default=None, min_length=1, max_length=20000)
    language: str | None = Field(default=None, min_length=1, max_length=32)
    voice: str | None = Field(default=None, max_length=64)


class LessonResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    title: str
    content: str
    language: str
    voice: str | None
    status: str
    audio_url: str | None
    download_url: str | None
    audio_duration_seconds: float | None
    audio_size_bytes: int | None
    error_message: str | None
    is_sample: bool = False
    created_at: datetime
    updated_at: datetime


class LessonListResponse(BaseModel):
    items: list[LessonResponse]
    total: int
