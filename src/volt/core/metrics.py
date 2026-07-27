"""Small rolling performance measurements for the local platform."""

from __future__ import annotations

from collections import defaultdict, deque
from threading import Lock


class PerformanceMetrics:
    def __init__(self, window: int = 100):
        self._values = defaultdict(lambda: deque(maxlen=window))
        self._lock = Lock()

    def record(self, name: str, milliseconds: float) -> None:
        with self._lock:
            self._values[name].append(round(milliseconds, 1))

    def snapshot(self) -> dict:
        with self._lock:
            return {name: {'average_ms': round(sum(values) / len(values), 1), 'samples': len(values)}
                    for name, values in self._values.items() if values}
