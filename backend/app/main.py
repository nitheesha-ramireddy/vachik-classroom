from __future__ import annotations

from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.routes import documents, health, languages, lessons, tts
from app.core.config import get_settings
from app.database.connection import Base, create_db_engine, create_session_factory
from app.services.audio_storage import AudioStorage
from app.services.tts.factory import create_tts_provider


@asynccontextmanager
async def lifespan(app: FastAPI):
    settings = get_settings()
    for p in [settings.storage_path, settings.audio_path, settings.upload_path, Path("./data")]:
        Path(p).mkdir(parents=True, exist_ok=True)

    engine = create_db_engine(settings.database_url)
    Base.metadata.create_all(bind=engine)
    app.state.engine = engine
    app.state.session_factory = create_session_factory(engine)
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
