"""Local command matching; AI providers can be added as a fallback later."""

from __future__ import annotations

import re
from dataclasses import dataclass

from rapidfuzz import fuzz, process


ARABIC_NORMALIZATION = str.maketrans({"أ": "ا", "إ": "ا", "آ": "ا", "ى": "ي", "ة": "ه"})


def normalize_text(value: str) -> str:
    value = value.lower().translate(ARABIC_NORMALIZATION)
    value = re.sub(r"[\u064b-\u065f\u0670\u0640]", "", value)
    return re.sub(r"\s+", " ", re.sub(r"[^\w\s]", " ", value)).strip()


@dataclass(frozen=True)
class MatchResult:
    answer: str | None
    confidence: float
    suggestions: list[str]


def match_command(text: str, commands: list[tuple[str, str]], threshold: float = 85) -> MatchResult:
    normalized = normalize_text(text)
    if not normalized or not commands:
        return MatchResult(None, 0, [])

    questions = [normalize_text(question) for question, _ in commands]
    for index, question in enumerate(questions):
        if normalized == question or normalized in question or question in normalized:
            return MatchResult(commands[index][1], 100, [])

    best = process.extract(normalized, questions, scorer=fuzz.ratio, limit=3)
    suggestions = [commands[index][0] for _, _, index in best]
    if best and best[0][1] >= threshold:
        return MatchResult(commands[best[0][2]][1], float(best[0][1]), suggestions[1:])
    return MatchResult(None, float(best[0][1]) if best else 0, suggestions)
