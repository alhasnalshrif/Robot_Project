"""In-process event bus: intentionally local, synchronous, and dependency-free."""

from __future__ import annotations

from dataclasses import asdict, dataclass
from threading import Lock
from time import time
from typing import Any, Callable


@dataclass(frozen=True)
class Event:
    name: str
    payload: dict[str, Any]
    created_at: float


class EventBus:
    def __init__(self, history_size: int = 100):
        self._handlers: dict[str, list[Callable[[Event], None]]] = {}
        self._history: list[Event] = []
        self._history_size = history_size
        self._lock = Lock()

    def subscribe(self, name: str, handler: Callable[[Event], None]) -> None:
        with self._lock:
            self._handlers.setdefault(name, []).append(handler)

    def publish(self, name: str, **payload: Any) -> Event:
        event = Event(name, payload, time())
        with self._lock:
            self._history = (self._history + [event])[-self._history_size:]
            handlers = [*self._handlers.get(name, []), *self._handlers.get('*', [])]
        for handler in handlers:
            try:
                handler(event)
            except Exception:
                pass
        return event

    def recent(self, limit: int = 30) -> list[dict[str, Any]]:
        with self._lock:
            return [asdict(event) for event in self._history[-limit:]][::-1]
