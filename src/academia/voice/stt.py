"""Speech-to-text with faster-whisper, running locally on the CPU."""

from typing import Any

import numpy as np

from academia.voice.wav import SAMPLE_RATE

# Whisper tiende a "arreglar" la gramática al transcribir. Esta pista le pide
# que respete lo que se dice: queremos los errores del alumno tal cual.
LEARNER_PROMPT = (
    "The speaker is a language learner. Transcribe exactly what is said, mistakes included."
)
MIN_SECONDS = 0.3  # menos que esto no es una frase


class SpeechToText:
    """Turns recorded audio (16 kHz mono float32) into text."""

    def __init__(self, model_size: str = "small", language: str | None = None, model: Any = None):
        self.model_size = model_size
        self.language = language  # código ISO ("en") o None para detectarlo
        self._model = model  # se puede inyectar uno falso en los tests

    def load(self) -> Any:
        """Load the Whisper model the first time it is needed (it takes a few seconds).

        La primera vez descarga el modelo de Hugging Face (~500 MB para "small").
        int8 = pesos cuantizados: algo menos preciso pero mucho más rápido en CPU.
        """
        if self._model is None:
            from faster_whisper import WhisperModel

            self._model = WhisperModel(self.model_size, device="cpu", compute_type="int8")
        return self._model

    def transcribe(self, audio: np.ndarray, language: str | None = None) -> str:
        """Transcribe audio. `language` overrides the default one (the web serves many)."""
        if audio.size < MIN_SECONDS * SAMPLE_RATE:
            return ""
        segments, _info = self.load().transcribe(
            audio,
            language=language or self.language,
            beam_size=5,
            vad_filter=True,  # ignora los silencios
            initial_prompt=LEARNER_PROMPT,
            condition_on_previous_text=False,
        )
        return " ".join(segment.text.strip() for segment in segments).strip()


def decode_audio(file: Any) -> np.ndarray:
    """Turn an uploaded audio file (webm, ogg, wav...) into 16 kHz mono samples.

    faster-whisper trae PyAV (FFmpeg), que entiende el formato que graba el navegador.
    """
    from faster_whisper import decode_audio as whisper_decode

    return whisper_decode(file, sampling_rate=SAMPLE_RATE)
