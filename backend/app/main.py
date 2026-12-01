from __future__ import annotations

from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import inspect, text

from app.api.routes import documents, health, languages, lessons, tts
from app.core.config import get_settings
from app.database.connection import Base, create_db_engine, create_session_factory
from app.services.audio_storage import AudioStorage
from app.services.tts.factory import create_tts_provider

CURATED_SAMPLES = [
    {
        "title": "The Solar System",
        "language": "en",
        "content": (
            "The Sun is at the center of our solar system. Eight planets revolve around it, "
            "including Mercury, Venus, Earth, Mars, Jupiter, Saturn, Uranus, and Neptune. "
            "Earth is the third planet from the Sun and the only known planet that supports life. "
            "Each planet follows an orbit, which is the path it takes around the Sun."
        ),
    },
    {
        "title": "నీటి చక్రం",
        "language": "te",
        "content": (
            "నీటి చక్రం అంటే నీరు ఆవిరిగా మారి, మేఘాలుగా ఏర్పడి, వర్షంగా తిరిగి భూమికి చేరే ప్రక్రియ. "
            "సూర్యరశ్మి వల్ల నదులు, సరస్సులు, సముద్రాలలోని నీరు ఆవిరి అవుతుంది. "
            "ఆ ఆవిరి పైకి వెళ్లి చల్లబడినప్పుడు మేఘాలుగా మారుతుంది. "
            "మేఘాలలోని నీరు వర్షంగా భూమిపై పడుతుంది. ఈ ప్రక్రియ ప్రకృతిలో నీటి సమతుల్యతను కాపాడుతుంది."
        ),
    },
]

E2E_TEST_TITLES = {
    "E2E English Lesson",
    "E2E Telugu Lesson",
    "Library E2E Lesson",
    "Delete Me Lesson",
    "Regenerate Lesson",
}


def _ensure_schema_and_seed(engine, session_factory) -> None:
    inspector = inspect(engine)
    if "lessons" in inspector.get_table_names():
        cols = {c["name"] for c in inspector.get_columns("lessons")}
        if "is_sample" not in cols:
            with engine.begin() as conn:
                conn.execute(
                    text("ALTER TABLE lessons ADD COLUMN is_sample BOOLEAN NOT NULL DEFAULT 0")
                )

    db = session_factory()
    try:
        # Remove obvious E2E/test artifacts from old runs, but never touch real user lessons.
        from app.models.lesson import Lesson

        for title in E2E_TEST_TITLES:
            stale = (
                db.query(Lesson)
                .filter(Lesson.title == title, Lesson.is_sample.is_(False))
                .all()
            )
            for lesson in stale:
                db.delete(lesson)
        db.commit()

        existing_samples = {
            (lesson.title, lesson.language)
            for lesson in db.query(Lesson).filter(Lesson.is_sample.is_(True)).all()
        }
        for sample in CURATED_SAMPLES:
            key = (sample["title"], sample["language"])
            if key in existing_samples:
                continue
            db.add(
                Lesson(
                    title=sample["title"],
                    content=sample["content"],
                    language=sample["language"],
                    voice=None,
                    status="draft",
                    is_sample=True,
                )
            )
        db.commit()
    finally:
        db.close()


@asynccontextmanager
async def lifespan(app: FastAPI):
    settings = get_settings()
    for p in [settings.storage_path, settings.audio_path, settings.upload_path, Path("./data")]:
        Path(p).mkdir(parents=True, exist_ok=True)

    engine = create_db_engine(settings.database_url)
    Base.metadata.create_all(bind=engine)
    session_factory = create_session_factory(engine)
    _ensure_schema_and_seed(engine, session_factory)
    app.state.engine = engine
    app.state.session_factory = session_factory
    app.state.tts_provider = create_tts_provider(settings)
    app.state.audio_storage = AudioStorage(settings.audio_path)
    yield
    engine.dispose()


def create_app() -> FastAPI:
    settings = get_settings()
    app = FastAPI(title=settings.app_name, lifespan=lifespan)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origin_list,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    app.include_router(health.router, prefix="/api", tags=["health"])
    app.include_router(languages.router, prefix="/api", tags=["languages"])
    app.include_router(lessons.router, prefix="/api", tags=["lessons"])
    app.include_router(documents.router, prefix="/api", tags=["documents"])
    app.include_router(tts.router, prefix="/api", tags=["tts"])
    return app


app = create_app()
