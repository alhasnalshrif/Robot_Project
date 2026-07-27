"""Responsive microphone recording with local VAD-ready capture.

Silero VAD is selected in the recognizer when installed; the inexpensive RMS
gate below remains a dependable offline fallback for constrained CPUs.
"""

from __future__ import annotations

from tempfile import NamedTemporaryFile

import numpy as np
import sounddevice as sd
from scipy.io import wavfile


def record_to_temp_wav(
    max_seconds: float = 8,
    sample_rate: int = 16_000,
    silence_seconds: float = 0.7,
) -> str:
    """Record until the speaker pauses instead of waiting a fixed duration.

    The first short blocks establish the room-noise floor. After speech starts,
    the capture ends on a natural pause; ``max_seconds`` only protects against
    a microphone left open accidentally.
    """
    if not 2 <= max_seconds <= 20 or not 0.3 <= silence_seconds <= 2:
        raise ValueError('Invalid local voice recording limits.')

    block_size = int(sample_rate * 0.1)
    max_blocks = int(max_seconds * sample_rate / block_size)
    silence_blocks_needed = max(1, int(silence_seconds * sample_rate / block_size))
    frames: list[np.ndarray] = []
    noise_samples: list[float] = []
    started = False
    silent_blocks = 0

    with sd.InputStream(samplerate=sample_rate, channels=1, dtype='int16', blocksize=block_size) as stream:
        for index in range(max_blocks):
            block, _overflowed = stream.read(block_size)
            rms = float(np.sqrt(np.mean(np.square(block.astype(np.float32)))))
            if index < 4:
                noise_samples.append(rms)
            noise_floor = float(np.median(noise_samples)) if noise_samples else 0.0
            speech_threshold = max(180.0, noise_floor * 3.0)
            is_speech = rms >= speech_threshold

            if is_speech:
                started = True
                silent_blocks = 0
            elif started:
                silent_blocks += 1

            # Keep pre-roll so the first consonant is not clipped.
            frames.append(block.copy())
            if started and silent_blocks >= silence_blocks_needed:
                break

    with NamedTemporaryFile(suffix='.wav', delete=False) as file:
        path = file.name
    audio = np.concatenate(frames, axis=0) if frames else np.zeros((1, 1), dtype=np.int16)
    wavfile.write(path, sample_rate, audio)
    return path
