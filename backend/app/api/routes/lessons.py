from __future__ import annotations

from fastapi import APIRouter, Depends, Query
from fastapi.responses import FileResponse

from app.api.deps import get_audio_storage, get_lesson_service
from app.core.exceptions import NotFoundError
from app.models.lesson import Lesson
from app.schemas.generation import GenerateRequest, GenerationResponse
from app.schemas.lesson import LessonCreate, LessonListResponse, LessonResponse
from app.services.audio_storage import AudioStorage
from app.services.lesson_service import LessonService

router = APIRouter()


def to_response(lesson: Lesson) -> LessonResponse:
    audio_url = f"/api/lessons/{lesson.id}/audio" if lesson.audio_path else None
    download_url = f"/api/lessons/{lesson.id}/download" if lesson.audio_path else None
    return LessonResponse(
        id=lesson.id,
        title=lesson.title,
        content=lesson.content,
        language=lesson.language,
        voice=lesson.voice,
        status=lesson.status,
        audio_url=audio_url,
        download_url=download_url,
        audio_duration_seconds=lesson.audio_duration_seconds,
        audio_size_bytes=lesson.audio_size_bytes,
        error_message=lesson.error_message,
        is_sample=bool(getattr(lesson, "is_sample", False)),
        created_at=lesson.created_at,
        updated_at=lesson.updated_at,
    )


@router.get("/lessons", response_model=LessonListResponse)
def list_lessons(
    q: str | None = Query(default=None),
    language: str | None = Query(default=None),
    service: LessonService = Depends(get_lesson_service),
):
    lessons = service.list_lessons(q=q, language=language)
    return LessonListResponse(items=[to_response(lesson) for lesson in lessons], total=len(lessons))


@router.post("/lessons", response_model=LessonResponse, status_code=201)
def create_lesson(payload: LessonCreate, service: LessonService = Depends(get_lesson_service)):
    lesson = service.create_lesson(payload)
    return to_response(lesson)


@router.get("/lessons/{lesson_id}", response_model=LessonResponse)
def get_lesson(lesson_id: str, service: LessonService = Depends(get_lesson_service)):
    return to_response(service.get_lesson(lesson_id))


@router.delete("/lessons/{lesson_id}", status_code=204)
def delete_lesson(lesson_id: str, service: LessonService = Depends(get_lesson_service)):
    service.delete_lesson(lesson_id)
    return None


@router.post("/lessons/{lesson_id}/generate", response_model=GenerationResponse)
def generate_lesson_audio(
    lesson_id: str,
    payload: GenerateRequest | None = None,
    service: LessonService = Depends(get_lesson_service),
):
    voice = payload.voice if payload else None
    lesson = service.generate_audio(lesson_id, voice=voice)
    return GenerationResponse(
        lesson_id=lesson.id,
        status=lesson.status,
        message="Audio generated successfully.",
        audio_url=f"/api/lessons/{lesson.id}/audio" if lesson.audio_path else None,
        download_url=f"/api/lessons/{lesson.id}/download" if lesson.audio_path else None,
        duration_seconds=lesson.audio_duration_seconds,
        language=lesson.language,
        voice=lesson.voice,
    )


@router.get("/lessons/{lesson_id}/generation-progress")
def get_lesson_generation_progress(lesson_id: str):
    from app.services.generation_progress import get_progress

    progress = get_progress(lesson_id)
    if progress is None:
        return {
            "lesson_id": lesson_id,
            "status": "idle",
            "current_chunk": 0,
            "total_chunks": 0,
            "percent": 0,
            "message": "",
        }
    return progress.to_dict()


@router.get("/lessons/{lesson_id}/audio")
def get_lesson_audio(
    lesson_id: str,
    service: LessonService = Depends(get_lesson_service),
    storage: AudioStorage = Depends(get_audio_storage),
):
    lesson = service.get_lesson(lesson_id)
    if not lesson.audio_path:
        raise NotFoundError("Audio not generated for this lesson")
    path = storage.path_for(lesson.audio_path)
    if not path.exists():
        raise NotFoundError("Audio file missing")
    return FileResponse(path, media_type="audio/wav", filename=path.name)


@router.get("/lessons/{lesson_id}/download")
def download_lesson_audio(
    lesson_id: str,
    service: LessonService = Depends(get_lesson_service),
    storage: AudioStorage = Depends(get_audio_storage),
):
    lesson = service.get_lesson(lesson_id)
    if not lesson.audio_path:
        raise NotFoundError("Audio not generated for this lesson")
    path = storage.path_for(lesson.audio_path)
    if not path.exists():
        raise NotFoundError("Audio file missing")
    return FileResponse(path, media_type="audio/wav", filename=f"{lesson.title}.wav")
