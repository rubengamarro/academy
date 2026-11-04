"""Text-to-speech with Piper: neural voices that run locally on the CPU."""

from pathlib import Path
from typing import Any

import numpy as np


class TextToSpeech:
    """Speaks text with one Piper voice."""

    def __init__(
        self,
        voice_name: str,
        voices_dir: Path,
        length_scale: float = 1.0,
        voice: Any = None,
    ) -> None:
        self.voice_name = voice_name
        self.voices_dir = voices_dir
        # length_scale > 1 habla más despacio (útil para principiantes).
        self.length_scale = length_scale
        self._voice = voice  # se puede inyectar una falsa en los tests

    @property
    def model_path(self) -> Path:
        return self.voices_dir / f"{self.voice_name}.onnx"

    def load(self) -> Any:
        """Download the voice the first time (~60 MB) and load it."""
        if self._voice is None:
            from piper import PiperVoice
            from piper.download_voices import download_voice

            if not self.model_path.exists():
                self.voices_dir.mkdir(parents=True, exist_ok=True)
                download_voice(self.voice_name, self.voices_dir)
            self._voice = PiperVoice.load(self.model_path)
        return self._voice

    def synthesize(self, text: str) -> tuple[np.ndarray, int]:
        """Return (audio, sample_rate) for `text`."""
        from piper import SynthesisConfig

        config = SynthesisConfig(length_scale=self.length_scale)
        chunks = list(self.load().synthesize(text, syn_config=config))
        if not chunks:
            return np.zeros(0, dtype=np.float32), 22_050
        audio = np.concatenate([chunk.audio_float_array for chunk in chunks])
        return audio.astype(np.float32), chunks[0].sample_rate

    def speak(self, text: str) -> None:
        """Say `text` on this computer's speakers (terminal only: the web plays it itself)."""
        from academia.voice.audio import play  # necesita tarjeta de sonido

        if text.strip():
            play(*self.synthesize(text))
