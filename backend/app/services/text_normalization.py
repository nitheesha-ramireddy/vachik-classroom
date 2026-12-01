from __future__ import annotations

import re


def normalize_numbers(text: str, language: str) -> str:
    """Convert digit sequences to words for TTS input.

    Explicit normalization to avoid silent digit loss. Handles integers,
    comma-grouped integers, and simple decimals.
    """
    if not text or not re.search(r"\d", text):
        return text

    lang = "te" if language == "te" else "en" if language == "en" else None
    if lang is None:
        return text

    def repl(match: re.Match[str]) -> str:
        raw = match.group(0)
        sign = ""
        num = raw
        if num.startswith("-"):
            sign = "minus " if lang == "en" else "మೈನస్ "
            num = num[1:]
        # Strip comma grouping
        plain = num.replace(",", "")
        try:
            from num2words import num2words

            if "." in plain:
                # num2words handles decimal strings/floats; keep as string-based float
                words = num2words(float(plain), lang=lang)
            else:
                words = num2words(int(plain), lang=lang)
            return f"{sign}{words}"
        except Exception:
            return raw

    pattern = re.compile(r"-?(?:\d{1,3}(?:,\d{3})+|\d+\.\d+|\d+)")
    return pattern.sub(repl, text)
