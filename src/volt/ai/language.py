"""Small language detector for selecting the right VOLT prompt."""

import re


def detect_language(text: str, fallback: str = 'en') -> str:
    return 'ar' if re.search(r'[\u0600-\u06ff]', text or '') else fallback
