from __future__ import annotations

import html
import io
import re
from pathlib import Path

from pypdf import PdfReader

SUPPORTED_EXTENSIONS = {".txt", ".pdf", ".docx", ".pptx"}
EXTENSION_LABELS = {".txt": "TXT", ".pdf": "PDF", ".docx": "DOCX", ".pptx": "PPTX"}
DEFAULT_MAX_UPLOAD_BYTES = {
    ".txt": 100 * 1024,
    ".docx": 5 * 1024 * 1024,
    ".pdf": 10 * 1024 * 1024,
    ".pptx": 10 * 1024 * 1024,
}


class DocumentParseError(ValueError):
    pass


class ExtractedTextTooLongError(DocumentParseError):
    def __init__(self, text: str, character_count: int, max_chars: int):
        self.text = text
        self.character_count = character_count
        self.max_chars = max_chars
        super().__init__(
            f"Extracted text is too long ({character_count} characters). "
            f"Maximum allowed is {max_chars}. Please shorten or edit the content."
        )


def get_extension(filename: str) -> str:
    return Path(filename or "").suffix.lower()


def validate_upload(
    filename: str, size_bytes: int, max_upload_bytes: dict[str, int] | None = None
) -> str:
    ext = get_extension(filename)
    limits = max_upload_bytes or DEFAULT_MAX_UPLOAD_BYTES
    if ext not in SUPPORTED_EXTENSIONS:
        allowed = ", ".join(EXTENSION_LABELS[e] for e in sorted(SUPPORTED_EXTENSIONS))
        raise DocumentParseError(
            f"Unsupported file type '{ext or 'unknown'}'. Supported formats: {allowed}."
        )
    limit = limits.get(ext)
    if limit is not None and size_bytes > limit:
        raise DocumentParseError(
            f"{EXTENSION_LABELS.get(ext, ext.upper())} file is too large "
            f"({_fmt_bytes(size_bytes)}). Maximum allowed is {_fmt_bytes(limit)}."
        )
    if size_bytes <= 0:
        raise DocumentParseError("The uploaded file is empty.")
    return ext


def sniff_file_type(content: bytes, ext: str) -> None:
    head = content[:8]
    if ext == ".pdf":
        if not head.startswith(b"%PDF"):
            raise DocumentParseError("The file does not appear to be a valid PDF document.")
    elif ext in {".docx", ".pptx"}:
        if not head.startswith(b"PK"):
            raise DocumentParseError(
                f"The file does not appear to be a valid {EXTENSION_LABELS[ext]} document."
            )
    elif ext == ".txt":
        # TXT has no strict magic; reject obvious binary signatures.
        if (
            head.startswith(b"PK")
            or head.startswith(b"%PDF")
            or b"\x00" in content[:1024]
        ):
            raise DocumentParseError(
                "The file does not appear to be a valid plain text document."
            )


def extract_text_from_file(
    filename: str,
    content: bytes,
    max_chars: int,
    max_upload_bytes: dict[str, int] | None = None,
) -> str:
    ext = validate_upload(filename, len(content), max_upload_bytes)
    sniff_file_type(content, ext)

    if ext == ".txt":
        text = _extract_txt(content)
    elif ext == ".pdf":
        text = _extract_pdf(content)
    elif ext == ".docx":
        text = _extract_docx(content)
    elif ext == ".pptx":
        text = _extract_pptx(content)
    else:  # pragma: no cover
        raise DocumentParseError("Unsupported file type.")

    text = normalize_extracted_text(text)
    if not text:
        raise DocumentParseError("No readable text was found in the document.")

    if len(text) > max_chars:
        raise ExtractedTextTooLongError(text=text, character_count=len(text), max_chars=max_chars)
    return text


def normalize_extracted_text(text: str) -> str:
    """Normalize extracted document text while preserving meaningful content."""
    if not text:
        return ""
    text = html.unescape(text)
    text = text.replace("\r\n", "\n").replace("\r", "\n").replace("\t", " ")
    text = re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]", "", text)
    text = "\n".join(line.rstrip() for line in text.split("\n"))
    text = re.sub(r"\n{3,}", "\n\n", text)
    text = re.sub(r"[ ]{2,}", " ", text)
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


def _extract_docx(content: bytes) -> str:
    try:
        from docx import Document
    except Exception as e:  # pragma: no cover
        raise DocumentParseError("DOCX support is not available on the server.") from e
    try:
        doc = Document(io.BytesIO(content))
    except Exception as e:
        raise DocumentParseError(f"Unable to read DOCX: {e}") from e

    parts: list[str] = []
    for para in doc.paragraphs:
        text = (para.text or "").strip()
        if not text:
            continue
        style = (para.style.name or "").lower() if para.style and para.style.name else ""
        if "heading" in style:
            parts.append(f"\n{text}\n")
        else:
            parts.append(text)
    # Tables often contain important lesson content
    for table in doc.tables:
        for row in table.rows:
            cells = [c.text.strip() for c in row.cells if c.text and c.text.strip()]
            if cells:
                # de-duplicate adjacent identical cells
                dedup: list[str] = []
                for c in cells:
                    if not dedup or dedup[-1] != c:
                        dedup.append(c)
                parts.append(" | ".join(dedup))
    return "\n".join(parts)


def _extract_pptx(content: bytes) -> str:
    try:
        from pptx import Presentation
    except Exception as e:  # pragma: no cover
        raise DocumentParseError("PPTX support is not available on the server.") from e
    try:
        prs = Presentation(io.BytesIO(content))
    except Exception as e:
        raise DocumentParseError(f"Unable to read PPTX: {e}") from e

    parts: list[str] = []
    for idx, slide in enumerate(prs.slides, start=1):
        slide_parts: list[str] = []
        for shape in slide.shapes:
            if not hasattr(shape, "has_text_frame") or not shape.has_text_frame:
                continue
            for para in shape.text_frame.paragraphs:
                if para.runs:
                    text = "".join(run.text for run in para.runs).strip()
                else:
                    text = (para.text or "").strip()
                if text:
                    slide_parts.append(text)
        if slide_parts:
            # first line often title
            parts.append(f"Slide {idx}: {slide_parts[0]}")
            for line in slide_parts[1:]:
                parts.append(line)
            parts.append("")
    return "\n".join(parts)


def _fmt_bytes(n: int) -> str:
    if n < 1024:
        return f"{n} B"
    if n < 1024 * 1024:
        return f"{n / 1024:.0f} KB" if n % 1024 == 0 else f"{n / 1024:.1f} KB"
    mb = n / (1024 * 1024)
    return f"{mb:.0f} MB" if mb.is_integer() else f"{mb:.1f} MB"
