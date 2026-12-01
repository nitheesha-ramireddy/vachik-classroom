from fastapi import APIRouter, Depends, File, UploadFile

from app.api.deps import get_app_settings
from app.core.config import Settings
from app.core.exceptions import ValidationAppError
from app.services.document_parser import DocumentParseError, extract_text_from_file

router = APIRouter()


@router.post("/documents/extract")
async def extract_document(
    file: UploadFile = File(...),
    settings: Settings = Depends(get_app_settings),
):
    filename = file.filename or "upload"
    content = await file.read()
    if len(content) > settings.max_upload_size_bytes:
        raise ValidationAppError(
            f"File is too large. Maximum upload size is {settings.max_upload_size_mb} MB."
        )
    raw_text = ""
    try:
        # Keep raw decoded/extracted text for user reference.
        ext = filename.lower().rsplit(".", 1)[-1] if "." in filename else ""
        if ext == "txt":
            from app.services.document_parser import _extract_txt

            raw_text = _extract_txt(content).strip()
        elif ext == "pdf":
            from app.services.document_parser import _extract_pdf

            raw_text = _extract_pdf(content).strip()
        text = extract_text_from_file(filename, content, settings.max_text_length)
    except DocumentParseError as e:
        raise ValidationAppError(str(e)) from e
    return {
        "filename": filename,
        "text": text,
        "raw_text": raw_text,
        "character_count": len(text),
    }
