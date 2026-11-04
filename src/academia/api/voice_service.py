"""Voice for the web: transcribe what the browser recorded and synthesize replies.

El micrófono y los altavoces están en el navegador; el servidor solo convierte:
audio -> texto (Whisper) y texto -> audio WAV (Piper). Los modelos tardan en
cargar, así que se cargan la primera vez y se reutilizan.
"""

import threading
from pathlib import Path
from typing import Any, BinaryIO

from academia.config import Settings
from academia.languages import Language


class VoiceUnavailableError(RuntimeError):
    """The optional voice libraries are not installed (pip install -e ".[voice]")."""


class VoiceService:
    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self._stt: Any = None  # SpeechToText (se importa solo si hay voz instalada)
        self._voices: dict[tuple[str, float], Any] = {}  # TextToSpeech por voz y velocidad
        self._lock = threading.Lock()  # los modelos no son para usar desde varios hilos a la vez

    def _speech_to_text(self) -> Any:
        if self._stt is None:
            try:
                from academia.voice.stt import SpeechToText
            except ImportError as error:
                raise VoiceUnavailableError(str(error)) from error
            self._stt = SpeechToText(self.settings.whisper_model)
        return self._stt

    def transcribe(self, file: BinaryIO, language: Language) -> str:
        try:
            from academia.voice.stt import decode_audio
        except ImportError as error:
            raise VoiceUnavailableError(str(error)) from error
        with self._lock:
            audio = decode_audio(file)
            return self._speech_to_text().transcribe(audio, language=language.whisper_code)

    def synthesize(self, text: str, language: Language, slow: bool = False) -> bytes:
        try:
            from academia.voice.tts import TextToSpeech
            from academia.voice.wav import wav_bytes
        except ImportError as error:
            raise VoiceUnavailableError(str(error)) from error
        speed = 1.25 if slow else 1.0  # length_scale de Piper: más alto = más despacio
        with self._lock:
            key = (language.piper_voice, speed)
            if key not in self._voices:
                self._voices[key] = TextToSpeech(
                    language.piper_voice, Path(self.settings.voices_dir), length_scale=speed
                )
            audio, rate = self._voices[key].synthesize(text)
        return wav_bytes(audio, rate)
