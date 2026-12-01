from __future__ import annotations

import threading
from dataclasses import asdict, dataclass
from datetime import UTC, datetime


@dataclass
class GenerationProgress:
    lesson_id: str
    status: str  # idle|preparing|generating|complete|failed
    current_chunk: int = 0
    total_chunks: int = 0
    percent: int = 0
    message: str = ""
    updated_at: str = ""

    def to_dict(self) -> dict[str, object]:
        return asdict(self)


_lock = threading.Lock()
_progress: dict[str, GenerationProgress] = {}


def _now() -> str:
    return datetime.now(UTC).isoformat()


def set_progress(
    lesson_id: str,
    *,
    status: str,
    current_chunk: int = 0,
    total_chunks: int = 0,
    percent: int = 0,
    message: str = "",
) -> GenerationProgress:
    p = GenerationProgress(
        lesson_id=lesson_id,
        status=status,
        current_chunk=current_chunk,
        total_chunks=total_chunks,
        percent=max(0, min(100, int(percent))),
        message=message,
        updated_at=_now(),
    )
    with _lock:
        _progress[lesson_id] = p
    return p


def get_progress(lesson_id: str) -> GenerationProgress | None:
    with _lock:
        p = _progress.get(lesson_id)
        return GenerationProgress(**asdict(p)) if p else None


def clear_progress(lesson_id: str) -> None:
    with _lock:
        _progress.pop(lesson_id, None)
