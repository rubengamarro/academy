"""Voice input/output for the chat: listen to the student, speak the tutor's replies."""

from collections.abc import Callable

import numpy as np

from academia.voice.audio import record_until_enter
from academia.voice.stt import SpeechToText
from academia.voice.tts import TextToSpeech


class VoiceIO:
    """Glue between the microphone, Whisper, Piper and the speakers."""

    def __init__(
        self,
        stt: SpeechToText,
        tts: TextToSpeech,
        record: Callable[[], np.ndarray] = record_until_enter,
    ) -> None:
        self.stt = stt
        self.tts = tts
        self.record = record  # inyectable: en los tests no hay micrófono

    def load(self) -> None:
        """Load both models now so the first turn doesn't wait for them."""
        self.stt.load()
        self.tts.load()

    def listen(self) -> str:
        """Record until Enter and return the transcription ("" if nothing was understood)."""
        print("   🎙  Grabando... pulsa Enter para terminar.", flush=True)
        audio = self.record()
        print("   Transcribiendo...", flush=True)
        return self.stt.transcribe(audio)

    def say(self, text: str) -> None:
        self.tts.speak(text)
