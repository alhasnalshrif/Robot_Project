"""Prepare AI replies for clear local speech synthesis."""

from __future__ import annotations

import re


def clean_for_speech(text: str, maximum_characters: int = 420) -> str:
    """Remove UI/Markdown noise and keep a short, speakable response."""
    value = str(text or "")
    value = re.sub(r"```.*?```", "", value, flags=re.DOTALL)
    value = re.sub(r"https?://\\S+", "", value)
    value = re.sub(r"[*_`#>|~]", "", value)
    value = re.sub(r"[\\U00010000-\\U0010ffff]", "", value)
    value = re.sub(r"\\s+", " ", value).strip()
    if len(value) <= maximum_characters:
        return value

    shortened = value[:maximum_characters]
    sentence_end = max(shortened.rfind("."), shortened.rfind("؟"), shortened.rfind("!"))
    return (shortened[: sentence_end + 1] if sentence_end > 80 else shortened).strip()
