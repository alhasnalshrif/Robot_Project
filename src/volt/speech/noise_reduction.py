"""Best-effort offline DeepFilterNet2 enhancement."""

from __future__ import annotations

import os
from tempfile import NamedTemporaryFile


def enhance_for_stt(path: str) -> str:
    """Return an enhanced WAV when DeepFilterNet is available, else ``path``."""
    try:
        from df.enhance import enhance, init_df, load_audio, save_audio
        model, state, _ = init_df()
        audio, _ = load_audio(path, sr=state.sr())
        enhanced = enhance(model, state, audio)
        with NamedTemporaryFile(suffix=".wav", delete=False) as output:
            output_path = output.name
        save_audio(output_path, enhanced, state.sr())
        return output_path
    except Exception:
        return path


def remove_if_temporary(path: str, original_path: str) -> None:
    if path != original_path:
        try:
            os.remove(path)
        except OSError:
            pass
