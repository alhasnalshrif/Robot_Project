"""Lightweight local multi-step planner for deterministic robot actions."""

from __future__ import annotations

from dataclasses import dataclass
import re

from ..services.intent_service import IntentEngine
from ..services.intent_service import normalize_text


@dataclass(frozen=True)
class PlanStep:
    tool: str
    arguments: dict
    label: str


class ToolPlanner:
    def __init__(self, intent_engine: IntentEngine):
        self.intent_engine = intent_engine

    def plan(self, text: str, locations: list[dict], knowledge_store=None) -> list[PlanStep]:
        parts = [part.strip() for part in re.split(r'\bthen\b|\band then\b|ثم|وبعدها|بعد ذلك', text, flags=re.I) if part.strip()]
        steps: list[PlanStep] = []
        for part in parts or [text]:
            intent = self.intent_engine.parse(part, locations)
            if intent.name == 'move' and intent.location_id and intent.confidence >= .70:
                steps.append(PlanStep('move_robot', {'location_id': intent.location_id}, f'Move to {intent.location_name}'))
            elif intent.name == 'move' and knowledge_store and any(word in normalize_text(part) for word in ('دكتور', 'doctor', 'استاذ', 'professor')):
                matches = knowledge_store.search(part, 3)
                steps.append(PlanStep('search_knowledge', {'query': part}, 'Find the requested staff location'))
                context = ' '.join(match['text'] for match in matches)
                resolved = next((location for location in locations if normalize_text(location['name']) in normalize_text(context)), None)
                if resolved:
                    steps.append(PlanStep('move_robot', {'location_id': resolved['id']}, f"Move to {resolved['name']}"))
            elif intent.name == 'return':
                steps.append(PlanStep('return_robot', {}, 'Return to home'))
            elif intent.name == 'stop':
                steps.append(PlanStep('stop_robot', {}, 'Stop robot'))
            elif any(word in part.lower() for word in ('announcement', 'announcements', 'اعلان', 'الإعلان', 'الاعلانات')):
                steps.append(PlanStep('get_announcements', {}, 'Read announcements'))
        return steps
