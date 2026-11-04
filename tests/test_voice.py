"""Tests for the voice package with fake models (no microphone, speakers or downloads)."""

import wave
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest

# La voz es opcional: si no está instalada, estos tests se saltan.
np = pytest.importorskip("numpy")
pytest.importorskip("sounddevice")

from academia.voice import audio as audio_module  # noqa: E402
from academia.voice.audio import SAMPLE_RATE, resample, save_wav  # noqa: E402
from academia.voice.io import VoiceIO  # noqa: E402
from academia.voice.languages import piper_voice, whisper_language  # noqa: E402
from academia.voice.stt import LEARNER_PROMPT, SpeechToText  # noqa: E402
from academia.voice.tts import TextToSpeech  # noqa: E402


class FakeWhisper:
    def __init__(self, *texts: str) -> None:
        self.texts = texts
        self.calls: list[dict[str, Any]] = []

    def transcribe(self, audio: Any, **kwargs: Any) -> tuple[list[SimpleNamespace], None]:
        self.calls.append(kwargs)
        return [SimpleNamespace(text=f" {t} ") for t in self.texts], None


class FakePiper:
    def __init__(self) -> None:
        self.texts: list[str] = []

    def synthesize(self, text: str, syn_config: Any = None) -> list[SimpleNamespace]:
        self.texts.append(text)
        self.length_scale = syn_config.length_scale
        chunk = SimpleNamespace(audio_float_array=np.ones(100, dtype=np.float32), sample_rate=22050)
        return [chunk, chunk]


def one_second() -> Any:
    return np.zeros(SAMPLE_RATE, dtype=np.float32)


# --- Idiomas -----------------------------------------------------------------------


def test_language_codes_and_voices() -> None:
    assert whisper_language("English") == "en"
    assert whisper_language("Klingon") is None  # Whisper lo detectará solo
    assert piper_voice(" french ") == "fr_FR-siwis-medium"
    with pytest.raises(ValueError):
        piper_voice("Klingon")


# --- Audio -------------------------------------------------------------------------


def test_save_wav_writes_16_bit_mono(tmp_path: Path) -> None:
    path = tmp_path / "test.wav"

    save_wav(path, np.array([0.0, 0.5, -2.0], dtype=np.float32), 22050)

    with wave.open(str(path)) as wav:
        assert (wav.getnchannels(), wav.getsampwidth(), wav.getframerate()) == (1, 2, 22050)
        assert wav.getnframes() == 3


def test_resample_changes_length() -> None:
    audio = np.zeros(22050, dtype=np.float32)  # 1 s a 22,05 kHz

    assert resample(audio, 22050).size == SAMPLE_RATE
    assert resample(audio, SAMPLE_RATE, SAMPLE_RATE).size == 22050


# --- STT ---------------------------------------------------------------------------


def test_transcribe_joins_segments_and_asks_for_learner_mistakes() -> None:
    whisper = FakeWhisper("Yesterday I go", "to the beach.")
    stt = SpeechToText(language="en", model=whisper)

    assert stt.transcribe(one_second()) == "Yesterday I go to the beach."
    assert whisper.calls[0]["language"] == "en"
    assert whisper.calls[0]["initial_prompt"] == LEARNER_PROMPT


def test_too_short_audio_is_not_transcribed() -> None:
    whisper = FakeWhisper("noise")
    stt = SpeechToText(model=whisper)

    assert stt.transcribe(np.zeros(100, dtype=np.float32)) == ""
    assert whisper.calls == []


# --- TTS ---------------------------------------------------------------------------


def test_synthesize_concatenates_chunks_and_uses_speed(tmp_path: Path) -> None:
    piper = FakePiper()
    tts = TextToSpeech("en_US-lessac-medium", tmp_path, length_scale=1.25, voice=piper)

    audio, rate = tts.synthesize("Hello!")

    assert audio.size == 200 and rate == 22050
    assert piper.length_scale == 1.25
    assert tts.model_path == tmp_path / "en_US-lessac-medium.onnx"


def test_speak_plays_audio_and_skips_empty_text(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    played: list[int] = []
    monkeypatch.setattr(audio_module, "play", lambda audio, rate: played.append(rate))
    piper = FakePiper()
    tts = TextToSpeech("en_US-lessac-medium", tmp_path, voice=piper)

    tts.speak("   ")
    tts.speak("Hello!")

    assert piper.texts == ["Hello!"]
    assert played == [22050]


# --- VoiceIO -----------------------------------------------------------------------


def test_voice_io_listens_and_speaks(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(audio_module, "play", lambda audio, rate: None)
    piper = FakePiper()
    voice = VoiceIO(
        SpeechToText(model=FakeWhisper("I like pizza")),
        TextToSpeech("en_US-lessac-medium", tmp_path, voice=piper),
        record=one_second,
    )

    assert voice.listen() == "I like pizza"
    voice.say("Great!")
    assert piper.texts == ["Great!"]
