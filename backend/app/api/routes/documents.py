from fastapi import APIRouter, Depends, File, UploadFile

from app.api.deps import get_app_settings
from app.core.config import Settings
from app.core.exceptions import ValidationAppError
from app.services.document_parser import (
    DocumentParseError,
    ExtractedTextTooLongError,
    extract_text_from_file,
    get_extension,
    sniff_file_type,
    validate_upload,
)

router = APIRouter()


async def _read_upload_with_limit(file: UploadFile, max_bytes: int) -> bytes:
    chunks: list[bytes] = []
    size = 0
    while True:
        chunk = await file.read(64 * 1024)
        if not chunk:
            break
        size += len(chunk)
        if size > max_bytes:
            raise ValidationAppError(
                f"File is too large. Maximum allowed size is {_fmt_bytes(max_bytes)}."
            )
        chunks.append(chunk)
    return b"".join(chunks)


def _fmt_bytes(n: int) -> str:
    if n < 1024:
        return f"{n} B"
    if n < 1024 * 1024:
        return f"{n / 1024:.0f} KB" if n % 1024 == 0 else f"{n / 1024:.1f} KB"
    mb = n / (1024 * 1024)
    return f"{mb:.0f} MB" if mb.is_integer() else f"{mb:.1f} MB"


@router.post("/documents/extract")
async def extract_document(
    file: UploadFile = File(...),
    settings: Settings = Depends(get_app_settings),
):
    filename = file.filename or "upload"
    ext = get_extension(filename)
    limits = settings.upload_limits_by_ext()
    max_bytes = limits.get(ext)
    if max_bytes is None:
        # validate_upload will raise a helpful error, but check size against global max
        max_bytes = settings.max_upload_size_bytes

    # Early reject by Content-Length if provided.
    content_length = file.size
    if content_length is not None and content_length > max_bytes:
        raise ValidationAppError(
            f"File is too large ({_fmt_bytes(content_length)}). "
            f"Maximum allowed for {ext.upper() or 'this file type'} is {_fmt_bytes(max_bytes)}."
        )

    content = await _read_upload_with_limit(file, max_bytes)

    try:
        # Validate extension/type/size rules explicitly
        validate_upload(filename, len(content), limits)
        sniff_file_type(content, ext)
    except DocumentParseError as e:
        raise ValidationAppError(str(e)) from e

    raw_text = ""
    try:
        from app.services.document_parser import (
            _extract_docx,
            _extract_pdf,
            _extract_pptx,
            _extract_txt,
        )

        if ext == ".txt":
            raw_text = _extract_txt(content)
        elif ext == ".pdf":
            raw_text = _extract_pdf(content)
        elif ext == ".docx":
            raw_text = _extract_docx(content)
        elif ext == ".pptx":
            raw_text = _extract_pptx(content)
    except Exception:
        raw_text = ""

    try:
        text = extract_text_from_file(
            filename,
            content,
            settings.max_extracted_text_length,
            max_upload_bytes=limits,
        )
    except ExtractedTextTooLongError as e:
        return {
            "filename": filename,
            "text": e.text,
            "raw_text": raw_text or e.text,
            "character_count": e.character_count,
            "over_limit": True,
            "limit": e.max_chars,
            "message": str(e),
        }
    except DocumentParseError as e:
        raise ValidationAppError(str(e)) from e

    return {
        "filename": filename,
        "text": text,
        "raw_text": raw_text,
        "character_count": len(text),
        "over_limit": False,
        "limit": settings.max_extracted_text_length,
    }
