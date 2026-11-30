from __future__ import annotations

from pathlib import Path

from pypdf import PdfReader

SUPPORTED_EXTENSIONS = {".txt", ".pdf"}


class DocumentParseError(ValueError):
    pass


def extract_text_from_file(filename: str, content: bytes, max_chars: int) -> str:
    ext = Path(filename).suffix.lower()
    if ext not in SUPPORTED_EXTENSIONS:
        raise DocumentParseError("Unsupported file type. Please upload a TXT or PDF file.")

    if not content:
        raise DocumentParseError("The uploaded file is empty.")

    if ext == ".txt":
        text = _extract_txt(content)
    elif ext == ".pdf":
        text = _extract_pdf(content)
    else:  # pragma: no cover
        raise DocumentParseError("Unsupported file type.")

    text = text.strip()
    if not text:
        raise DocumentParseError("No readable text was found in the document.")

    if len(text) > max_chars:
        raise DocumentParseError(
            f"Extracted text is too long ({len(text)} characters). Maximum allowed is {max_chars}."
        )
    return text


def _extract_txt(content: bytes) -> str:
    for encoding in ("utf-8", "utf-16", "latin-1"):
        try:
            return content.decode(encoding)
        except UnicodeDecodeError:
            continue
    raise DocumentParseError("Unable to decode TXT file. Please use UTF-8 text.")


def _extract_pdf(content: bytes) -> str:
    import io

    try:
        reader = PdfReader(io.BytesIO(content))
    except Exception as e:
        raise DocumentParseError(f"Unable to read PDF: {e}") from e

    parts: list[str] = []
    for page in reader.pages:
        try:
            page_text = page.extract_text() or ""
        except Exception:
            page_text = ""
        if page_text.strip():
            parts.append(page_text)
    return "\n\n".join(parts)
