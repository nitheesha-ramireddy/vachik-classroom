from __future__ import annotations

import html
import re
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

    text = normalize_extracted_text(text)
    if not text:
        raise DocumentParseError("No readable text was found in the document.")

    if len(text) > max_chars:
        raise DocumentParseError(
            f"Extracted text is too long ({len(text)} characters). Maximum allowed is {max_chars}."
        )
    return text


def normalize_extracted_text(text: str) -> str:
    """Normalize extracted document text while preserving meaningful content."""
    if not text:
        return ""
    # Decode HTML entities and numeric references.
    text = html.unescape(text)
    # Normalize line endings and tabs.
    text = text.replace("\r\n", "\n").replace("\r", "\n").replace("\t", " ")
    # Remove common invisible/control chars except newline.
    text = re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]", "", text)
    # Trim trailing whitespace on each line.
    text = "\n".join(line.rstrip() for line in text.split("\n"))
    # Collapse 3+ blank lines to a single blank line.
    text = re.sub(r"\n{3,}", "\n\n", text)
    # Collapse repeated spaces.
    text = re.sub(r"[ ]{2,}", " ", text)
    # Remove obvious repeated consecutive identical lines (common extraction artifact).
    lines = text.split("\n")
    deduped: list[str] = []
    for line in lines:
        stripped = line.strip()
        if (
            stripped
            and deduped
            and deduped[-1].strip() == stripped
            and len(stripped) < 120
        ):
            continue
        deduped.append(line)
    text = "\n".join(deduped)
    return text.strip()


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
