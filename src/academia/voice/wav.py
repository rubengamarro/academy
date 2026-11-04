"""Audio as numbers: sample rate, WAV files and resampling (only needs numpy).

El audio es un array de numpy con valores entre -1 y 1 (float32), una
muestra por cada instante. Whisper espera 16 kHz y mono.

Está separado de `audio.py` (micrófono y altavoces) porque el servidor web
no tiene tarjeta de sonido: allí solo necesitamos convertir audio, no oírlo.
"""

import io
import wave
from pathlib import Path

import numpy as np

SAMPLE_RATE = 16_000


def wav_bytes(audio: np.ndarray, sample_rate: int) -> bytes:
    """Encode float audio as a 16-bit mono WAV file in memory."""
    pcm = (np.clip(audio, -1.0, 1.0) * 32767).astype(np.int16)
    buffer = io.BytesIO()
    with wave.open(buffer, "wb") as wav:
        wav.setnchannels(1)
        wav.setsampwidth(2)
        wav.setframerate(sample_rate)
        wav.writeframes(pcm.tobytes())
    return buffer.getvalue()


def save_wav(path: Path, audio: np.ndarray, sample_rate: int) -> None:
    path.write_bytes(wav_bytes(audio, sample_rate))


def resample(audio: np.ndarray, from_rate: int, to_rate: int = SAMPLE_RATE) -> np.ndarray:
    """Change the sample rate with linear interpolation (good enough for speech)."""
    if from_rate == to_rate or audio.size == 0:
        return audio.astype(np.float32)
    duration = audio.size / from_rate
    new_times = np.linspace(0, duration, int(duration * to_rate), endpoint=False)
    old_times = np.arange(audio.size) / from_rate
    return np.interp(new_times, old_times, audio).astype(np.float32)
