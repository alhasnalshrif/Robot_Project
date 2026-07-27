"""Local Piper TTS with a pyttsx3 emergency fallback."""

from __future__ import annotations

from pathlib import Path
from tempfile import NamedTemporaryFile
from threading import Lock
import os
import platform
import subprocess
import wave

from .text_normalizer import clean_for_speech


class LocalTTS:
    def __init__(
        self,
        ar_model: str = "",
        en_model: str = "",
        ar_engine: str = "piper",
        ar_system_voice: str = "Majed",
    ):
        self.models = {"ar": ar_model, "en": en_model}
        self.ar_engine = ar_engine
        self.ar_system_voice = ar_system_voice
        self._lock = Lock()
        self._voices = {}

    def speak(self, text: str, lang: str, rate: int = 150) -> None:
        text = clean_for_speech(text)
        if not text:
            return
        model_path = self.models.get(lang) or self.models.get("en")
        with self._lock:
            if model_path and Path(model_path).is_file():
                try:
                    self._speak_with_piper(text, model_path)
                    return
                except Exception:
                    # The fallback preserves operation when a downloaded voice is invalid.
                    pass
            if lang == "ar" and self.ar_engine == "system" and self._speak_with_macos(text, rate):
                return
            self._speak_with_pyttsx3(text, lang, rate)

    def _speak_with_macos(self, text: str, rate: int) -> bool:
        """Use the installed macOS Arabic neural voice when available.

        This is fully local and is usually smoother than the small Piper Arabic
        model. Other operating systems transparently keep the Piper path.
        """
        if platform.system() != "Darwin":
            return False
        try:
            available = subprocess.run(
                ["/usr/bin/say", "-v", "?"], capture_output=True, text=True, check=True, timeout=3
            ).stdout
            if not any(line.startswith(f"{self.ar_system_voice} ") for line in available.splitlines()):
                return False
            subprocess.run(
                ["/usr/bin/say", "-v", self.ar_system_voice, "-r", str(max(120, min(rate, 190))), text],
                check=True,
                timeout=max(10, len(text) // 4),
            )
            return True
        except (OSError, subprocess.SubprocessError):
            return False

    def _speak_with_piper(self, text: str, model_path: str) -> None:
        from piper import PiperVoice
        import pygame

        with NamedTemporaryFile(suffix=".wav", delete=False) as temporary:
            output_path = temporary.name
        try:
            voice = self._voices.get(model_path)
            if voice is None:
                voice = PiperVoice.load(model_path)
                self._voices[model_path] = voice
            with wave.open(output_path, "wb") as wav_file:
                voice.synthesize_wav(text, wav_file)
            pygame.mixer.init()
            pygame.mixer.music.load(output_path)
            pygame.mixer.music.play()
            while pygame.mixer.music.get_busy():
                pygame.time.wait(50)
        finally:
            if os.path.exists(output_path):
                os.remove(output_path)

    @staticmethod
    def _speak_with_pyttsx3(text: str, lang: str, rate: int) -> None:
        import pyttsx3
        engine = pyttsx3.init()
        engine.setProperty("rate", rate)
        for voice in engine.getProperty("voices"):
            if (lang == "ar" and ("arabic" in voice.name.lower() or "ar" in voice.id.lower())) or (lang != "ar" and ("english" in voice.name.lower() or "en" in voice.id.lower())):
                engine.setProperty("voice", voice.id)
                break
        engine.say(text)
        engine.runAndWait()
        engine.stop()
