"""Check that text-to-speech and speech-to-text work.

Run:
    python scripts/check_voice.py           # Piper habla -> WAV -> Whisper transcribe (sin micro)
    python scripts/check_voice.py --play    # además lo oyes por los altavoces
    python scripts/check_voice.py --mic 5   # graba 5 s de tu micrófono y lo transcribe
"""

import argparse
import sys
import time
from pathlib import Path

from academia.config import load_settings
from academia.voice.audio import SAMPLE_RATE, VoiceError, play, record_seconds, resample, save_wav
from academia.voice.languages import piper_voice, whisper_language
from academia.voice.stt import SpeechToText
from academia.voice.tts import TextToSpeech

# Frase con errores a propósito: ¿los respeta Whisper al transcribir?
TEST_SENTENCE = "Yesterday I go to the beach and the water were very cold."


def main() -> int:
    parser = argparse.ArgumentParser(description="Comprueba la voz (TTS y STT).")
    parser.add_argument("--language", default="English")
    parser.add_argument("--play", action="store_true", help="Reproduce la frase sintetizada.")
    parser.add_argument("--mic", type=float, metavar="SEGUNDOS", help="Graba del micrófono.")
    args = parser.parse_args()

    settings = load_settings()
    stt = SpeechToText(settings.whisper_model, whisper_language(args.language))

    try:
        if args.mic:
            print(f"Grabando {args.mic:g} s... ¡habla ahora!")
            audio = record_seconds(args.mic)
        else:
            tts = TextToSpeech(piper_voice(args.language), Path(settings.voices_dir))
            print(f"TTS ({tts.voice_name}): {TEST_SENTENCE}")
            start = time.perf_counter()
            speech, rate = tts.synthesize(TEST_SENTENCE)
            print(f"  {speech.size / rate:.1f} s de audio en {time.perf_counter() - start:.1f} s")
            save_wav(Path("reports/check_voice.wav"), speech, rate)
            print("  Guardado en reports/check_voice.wav")
            if args.play:
                play(speech, rate)
            audio = resample(speech, rate, SAMPLE_RATE)
    except VoiceError as error:
        print(f"ERROR de audio: {error}")
        return 1

    print(f"STT (whisper {settings.whisper_model})... la primera vez descarga el modelo.")
    start = time.perf_counter()
    text = stt.transcribe(audio)
    print(f"  Transcripción ({time.perf_counter() - start:.1f} s): {text or '(nada)'}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
