"""Small rolling performance measurements for the local platform."""

from __future__ import annotations

from collections import defaultdict, deque
from math import ceil
from threading import Lock
from time import time


class PerformanceMetrics:
    def __init__(self, window: int = 100):
        self._values = defaultdict(lambda: deque(maxlen=window))
        self._lock = Lock()

    def record(self, name: str, milliseconds: float) -> None:
        with self._lock:
            self._values[name].append(round(milliseconds, 1))

    def snapshot(self) -> dict:
        with self._lock:
            measurements = {
                name: {
                    'average_ms': round(sum(values) / len(values), 1),
                    'min_ms': min(values), 'max_ms': max(values),
                    'p95_ms': sorted(values)[max(0, ceil(len(values) * .95) - 1)],
                    'samples': len(values),
                }
                for name, values in self._values.items() if values
            }
            return measurements

    def benchmark_report(self) -> dict:
        """A stable report payload suitable for dashboard and final presentation."""
        measurements = self.snapshot()
        labels = {
            'stt': 'STT', 'planning': 'Planning', 'tool': 'Tool execution',
            'tts': 'TTS', 'response_total': 'Total response',
        }
        all_measurements = {
            name: measurements.get(name, {'average_ms': None, 'min_ms': None, 'max_ms': None, 'p95_ms': None, 'samples': 0})
            for name in labels
        }
        return {
            'generated_at': time(),
            'measurements': all_measurements,
            'summary': [
                {'metric': labels[name], **data}
                for name, data in all_measurements.items()
            ],
        }
