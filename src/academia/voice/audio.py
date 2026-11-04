"""Microphone recording and playback on this computer (used by the terminal scripts).

Grabamos a 16 kHz y en mono porque es justo lo que espera Whisper. Las
utilidades que no necesitan tarjeta de sonido (WAV, remuestreo) están en
`wav.py`; se re-exportan aquí para no romper los imports antiguos.
"""

import numpy as np
import sounddevice as sd

from academia.voice.wav import SAMPLE_RATE, resample, save_wav, wav_bytes

__all__ = [
    "SAMPLE_RATE",
    "VoiceError",
    "play",
    "record_seconds",
    "record_until_enter",
    "resample",
    "save_wav",
    "wav_bytes",
]


class VoiceError(RuntimeError):
    """The microphone or the speakers could not be used."""


def record_until_enter() -> np.ndarray:
    """Record from the default microphone until the user presses Enter."""
    chunks: list[np.ndarray] = []

    def on_audio(indata: np.ndarray, frames: int, time: object, status: object) -> None:
        # sounddevice llama a esta función en otro hilo con cada trozo grabado.
        chunks.append(indata.copy())

    try:
        with sd.InputStream(samplerate=SAMPLE_RATE, channels=1, dtype="float32", callback=on_audio):
            input()
    except sd.PortAudioError as error:
        raise VoiceError(f"Could not use the microphone: {error}") from error
    if not chunks:
        return np.zeros(0, dtype=np.float32)
    return np.concatenate(chunks)[:, 0]


def record_seconds(seconds: float) -> np.ndarray:
    """Record a fixed number of seconds from the default microphone."""
    try:
        audio = sd.rec(int(seconds * SAMPLE_RATE), samplerate=SAMPLE_RATE, channels=1)
        sd.wait()
    except sd.PortAudioError as error:
        raise VoiceError(f"Could not use the microphone: {error}") from error
    return audio[:, 0].astype(np.float32)


def play(audio: np.ndarray, sample_rate: int) -> None:
    """Play audio on the default speakers and wait until it finishes."""
    try:
        sd.play(audio, sample_rate)
        sd.wait()
    except sd.PortAudioError as error:
        raise VoiceError(f"Could not play audio: {error}") from error
