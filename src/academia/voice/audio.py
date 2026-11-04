"""Microphone recording, playback and WAV files.

El audio es un array de numpy con valores entre -1 y 1 (float32), una
muestra por cada instante. Grabamos a 16 kHz y en mono porque es justo
lo que espera Whisper.
"""

import wave
from pathlib import Path

import numpy as np
import sounddevice as sd

SAMPLE_RATE = 16_000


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


def save_wav(path: Path, audio: np.ndarray, sample_rate: int) -> None:
    """Save float audio as a 16-bit mono WAV file."""
    pcm = (np.clip(audio, -1.0, 1.0) * 32767).astype(np.int16)
    with wave.open(str(path), "wb") as wav:
        wav.setnchannels(1)
        wav.setsampwidth(2)
        wav.setframerate(sample_rate)
        wav.writeframes(pcm.tobytes())


def resample(audio: np.ndarray, from_rate: int, to_rate: int = SAMPLE_RATE) -> np.ndarray:
    """Change the sample rate with linear interpolation (good enough for speech)."""
    if from_rate == to_rate or audio.size == 0:
        return audio.astype(np.float32)
    duration = audio.size / from_rate
    new_times = np.linspace(0, duration, int(duration * to_rate), endpoint=False)
    old_times = np.arange(audio.size) / from_rate
    return np.interp(new_times, old_times, audio).astype(np.float32)
