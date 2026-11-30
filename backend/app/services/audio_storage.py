from __future__ import annotations

import uuid
from pathlib import Path


class AudioStorage:
    def __init__(self, base_dir: str | Path):
        self.base_dir = Path(base_dir)
        self.base_dir.mkdir(parents=True, exist_ok=True)

    def save(self, audio_bytes: bytes, lesson_id: str, ext: str = "wav") -> str:
        safe_ext = ext.lstrip(".") or "wav"
        filename = f"{lesson_id}-{uuid.uuid4().hex}.{safe_ext}"
        path = self.base_dir / filename
        path.write_bytes(audio_bytes)
        return filename

    def path_for(self, filename: str) -> Path:
        # Prevent path traversal
        name = Path(filename).name
        return self.base_dir / name

    def exists(self, filename: str) -> bool:
        return self.path_for(filename).exists()

    def delete(self, filename: str | None) -> None:
        if not filename:
            return
        path = self.path_for(filename)
        if path.exists():
            path.unlink()
