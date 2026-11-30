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
    try:
        text = extract_text_from_file(filename, content, settings.max_text_length)
    except DocumentParseError as e:
        raise ValidationAppError(str(e)) from e
    return {
        "filename": filename,
        "text": text,
        "character_count": len(text),
    }
