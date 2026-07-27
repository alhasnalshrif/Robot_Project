"""Offline CPU speech recognition powered by Faster-Whisper.

The model is deliberately loaded lazily so the web dashboard can still start
on a machine before its speech model has been downloaded.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any

from .noise_reduction import enhance_for_stt, remove_if_temporary


@dataclass(frozen=True)
class Transcript:
    text: str
    language: str
    language_probability: float = 0.0


class FasterWhisperSTT:
    """Small INT8 local recognizer suitable for CPU-only deployments."""

    def __init__(self, model_path: str, compute_type: str = "int8", cpu_threads: int = 4, noise_reduction: bool = True):
        self.model_path = model_path
        self.compute_type = compute_type
        self.cpu_threads = cpu_threads
        self.noise_reduction = noise_reduction
        self._model: Any | None = None

    def _load(self):
        if self._model is None:
            from faster_whisper import WhisperModel
            self._model = WhisperModel(
                self.model_path, device="cpu", compute_type=self.compute_type,
                cpu_threads=self.cpu_threads,
            )
        return self._model

    def transcribe(self, path: str) -> Transcript:
        if not Path(path).is_file():
            return Transcript("", "en")
        input_path = enhance_for_stt(path) if self.noise_reduction else path
        try:
            segments, info = self._load().transcribe(
                input_path, beam_size=1, vad_filter=True,
                vad_parameters={"min_silence_duration_ms": 500},
            )
        finally:
            remove_if_temporary(input_path, path)
        text = " ".join(segment.text.strip() for segment in segments).strip()
        language = getattr(info, "language", "en") or "en"
        return Transcript(text, "ar" if language.startswith("ar") else "en", float(getattr(info, "language_probability", 0)))


def transcribe_wav(recognizer: FasterWhisperSTT | None, path: str) -> Transcript:
    """Compatibility entry point used by the Flask voice route."""
    return recognizer.transcribe(path) if recognizer else Transcript("", "en")
