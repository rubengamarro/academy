"""Chat with the conversation tutor in the terminal and get a report at the end.

Run:
    python scripts/chat.py --language English --level B1
    python scripts/chat.py --voice          # hablas por el micrófono y el tutor te contesta en voz
"""

from __future__ import annotations

import argparse
import sqlite3
import sys
from collections.abc import Iterator
from pathlib import Path
from typing import TYPE_CHECKING

import anthropic

from academia.agents.analyst import AnalystAgent
from academia.agents.conversation import CEFR_LEVELS, ConversationAgent
from academia.config import Settings, load_settings
from academia.db import Database
from academia.llm import LLMClient
from academia.report import SessionReport, render_markdown, save_report
from academia.session import TutoringSession

if TYPE_CHECKING:
    # Solo para los type hints: la voz se importa de verdad únicamente con --voice,
    # así el modo texto funciona sin tener instaladas las librerías de voz.
    from academia.voice.io import VoiceIO

EXIT_COMMANDS = {"/salir", "/exit"}
RESET_COMMAND = "/reiniciar"
SLOW_SPEECH = 1.25  # length_scale de Piper con --slow


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Conversa con el tutor de idiomas.")
    parser.add_argument("--language", default="English", help="Idioma a practicar.")
    parser.add_argument("--level", default="B1", choices=CEFR_LEVELS, help="Nivel MCER.")
    parser.add_argument(
        "--native-language", default="Spanish", help="Idioma de las explicaciones del informe."
    )
    parser.add_argument("--no-report", action="store_true", help="No generar informe al salir.")
    parser.add_argument("--voice", action="store_true", help="Habla y escucha al tutor.")
    parser.add_argument("--slow", action="store_true", help="Con --voice: el tutor habla despacio.")
    return parser.parse_args()


def build_voice(args: argparse.Namespace, settings: Settings) -> VoiceIO:
    """Create the voice input/output (imports the voice libraries only now)."""
    from academia.voice.io import VoiceIO
    from academia.voice.languages import piper_voice, whisper_language
    from academia.voice.stt import SpeechToText
    from academia.voice.tts import TextToSpeech

    stt = SpeechToText(settings.whisper_model, whisper_language(args.language))
    tts = TextToSpeech(
        piper_voice(args.language),
        Path(settings.voices_dir),
        length_scale=SLOW_SPEECH if args.slow else 1.0,
    )
    voice = VoiceIO(stt, tts)
    print("Cargando la voz (la primera vez descarga los modelos)...", flush=True)
    voice.load()
    return voice


def build_session(args: argparse.Namespace, llm: LLMClient) -> TutoringSession:
    tutor = ConversationAgent(llm, language=args.language, level=args.level)
    analyst = AnalystAgent(
        llm, language=args.language, level=args.level, native_language=args.native_language
    )
    return TutoringSession(tutor, analyst)


def print_stream(chunks: Iterator[str]) -> str:
    """Print the tutor's reply as it arrives and return the whole text."""
    print("\nTutor: ", end="", flush=True)
    parts = []
    for chunk in chunks:
        print(chunk, end="", flush=True)
        parts.append(chunk)
    print("\n")
    return "".join(parts)


def run_turn(chunks: Iterator[str], voice: VoiceIO | None = None) -> bool:
    """Show (and with --voice, say) one tutor reply. False if the model can't be reached."""
    try:
        reply = print_stream(chunks)
    except anthropic.APIConnectionError:
        print(
            "\nERROR: no hay conexión con el modelo. ¿Está Ollama levantado? (docker compose up -d)"
        )
        return False
    except anthropic.APIError as error:
        print(f"\nERROR de la API: {error}")
        return True
    if voice:
        from academia.voice.audio import VoiceError

        try:
            voice.say(reply)
        except VoiceError as error:
            print(f"AVISO: no se pudo reproducir la voz: {error}")
    return True


def read_student(voice: VoiceIO | None) -> str:
    """Read what the student types, or (with --voice and an empty line) what they say."""
    # lstrip("\ufeff"): algunas terminales de Windows cuelan un BOM invisible.
    prompt = "Tú (Enter para hablar, o escribe): " if voice else "Tú: "
    text = input(prompt).strip().lstrip("\ufeff")
    if text or not voice:
        return text

    from academia.voice.audio import VoiceError

    try:
        text = voice.listen()
    except VoiceError as error:
        print(f"   AVISO: {error}. Escribe tu mensaje.")
        return ""
    print(f"   Has dicho: {text}" if text else "   No te he entendido, prueba otra vez.")
    return text


def show_report(session: TutoringSession) -> SessionReport | None:
    """Ask the analyst for the end-of-session report, print it and save it as Markdown."""
    if not session.turns:
        print("No has escrito ningún mensaje, así que no hay informe.")
        return None

    print(f"\nPreparando tu informe ({len(session.turns)} mensajes). Puede tardar un poco...")

    def on_progress(number: int, total: int) -> None:
        print(f"  Analizando mensaje {number}/{total}...", flush=True)

    try:
        report = session.finish(on_progress)
    except KeyboardInterrupt:
        print("\nInforme cancelado.")
        return None
    except anthropic.APIError as error:
        print(f"\nERROR al generar el informe: {error}")
        return None

    print("\n" + render_markdown(report))
    print(f"Informe guardado en {save_report(report)}")
    return report


def store_report(report: SessionReport, db_path: str) -> None:
    """Keep the session in the database so later modules can use it."""
    try:
        with Database(db_path) as db:
            session_id = db.save_session(report)
    except sqlite3.Error as error:
        print(f"AVISO: no se pudo guardar la sesión en la base de datos: {error}")
        return
    print(f"Sesión #{session_id} guardada en {db_path}")


def main() -> int:
    args = parse_args()
    settings = load_settings()
    session = build_session(args, LLMClient(settings))
    voice = build_voice(args, settings) if args.voice else None

    print(f"Practicando {args.language} ({args.level}) con {settings.llm_model}.")
    print(f"Comandos: {RESET_COMMAND} para empezar de cero, /salir para terminar.")

    if not run_turn(session.start(), voice):
        return 1

    while True:
        try:
            user_text = read_student(voice)
        except (EOFError, KeyboardInterrupt):
            break
        if not user_text:
            continue
        if user_text.lower() in EXIT_COMMANDS:
            break
        if user_text.lower() == RESET_COMMAND:
            print("(Conversación reiniciada)")
            if not run_turn(session.restart_conversation(), voice):
                return 1
            continue
        if not run_turn(session.send(user_text), voice):
            return 1

    if not args.no_report:
        report = show_report(session)
        if report:
            store_report(report, settings.db_path)
    print("\n¡Hasta la próxima!")
    return 0


if __name__ == "__main__":
    sys.exit(main())
