"""Deterministic offline intent, entity, planning, and safety pipeline."""

from __future__ import annotations

from dataclasses import dataclass
import re

from rapidfuzz import fuzz, process

DOMAIN_VOCABULARY = ("معمل", "قاعة", "مدرج", "دكتور", "سكشن", "محاضرة", "مختبر", "روبوت")
MOVE_WORDS = ("اذهب", "روح", "وديني", "خذني", "go", "move", "take me", "navigate")
RETURN_WORDS = ("ارجع", "عودة", "القاعدة", "return", "go home", "home")
STOP_WORDS = ("قف", "توقف", "stop", "emergency")

ARABIC_NORMALIZATION = str.maketrans({"أ": "ا", "إ": "ا", "آ": "ا", "ى": "ي", "ة": "ه"})


def normalize_text(value: str) -> str:
    value = value.lower().translate(ARABIC_NORMALIZATION)
    value = re.sub(r"[\u064b-\u065f\u0670\u0640]", "", value)
    return re.sub(r"\s+", " ", re.sub(r"[^\w\s]", " ", value)).strip()


@dataclass(frozen=True)
class Intent:
    name: str
    location_id: int | None = None
    location_name: str | None = None
    confidence: float = 0.0


class IntentEngine:
    def parse(self, text: str, locations: list[dict]) -> Intent:
        normalized = normalize_text(text)
        if any(word in normalized for word in STOP_WORDS):
            return Intent("stop", confidence=1)
        if any(word in normalized for word in RETURN_WORDS):
            return Intent("return", confidence=1)
        if not any(word in normalized for word in MOVE_WORDS):
            return Intent("chat")
        if not locations:
            return Intent("move", confidence=0)
        choices = [normalize_text(location["name"]) for location in locations]
        result = process.extractOne(normalized, choices, scorer=fuzz.partial_ratio)
        if result and result[1] >= 70:
            location = locations[result[2]]
            return Intent("move", location["id"], location["name"], float(result[1]) / 100)
        return Intent("move", confidence=0)


class SafetyValidator:
    def validate(self, intent: Intent) -> tuple[bool, str]:
        if intent.name == "move" and (not intent.location_id or intent.confidence < 0.70):
            return False, "لم أتعرف على الوجهة بوضوح. يرجى ذكر اسم المكان مرة أخرى."
        return True, ""
