"""Conversation activity: chat with the tutor (text or voice) and get the session report."""

from __future__ import annotations

import sqlite3
from collections.abc import Iterator
from pathlib import Path
from typing import TYPE_CHECKING

import anthropic

from academia.activities.terminal import EXIT_COMMANDS, read_line
from academia.agents.analyst import AnalystAgent
from academia.agents.conversation import ConversationAgent
from academia.config import Settings
from academia.db import Database
from academia.llm import LLMClient
from academia.report import SessionReport, render_markdown, save_report
from academia.session import TutoringSession

if TYPE_CHECKING:
    # Solo para los type hints: la voz se importa de verdad únicamente si se usa,
    # así el modo texto funciona sin tener instaladas las librerías de voz.
    from academia.voice.io import VoiceIO

RESET_COMMAND = "/reiniciar"
SLOW_SPEECH = 1.25  # length_scale de Piper para hablar despacio


def build_session(
    llm: LLMClient, language: str, level: str, native_language: str
) -> TutoringSession:
    tutor = ConversationAgent(llm, language=language, level=level)
    analyst = AnalystAgent(llm, language=language, level=level, native_language=native_language)
    return TutoringSession(tutor, analyst)


def build_voice(settings: Settings, language: str, slow: bool = False) -> VoiceIO:
    """Create the voice input/output (imports the voice libraries only now)."""
    from academia.voice.io import VoiceIO
    from academia.voice.languages import piper_voice, whisper_language
    from academia.voice.stt import SpeechToText
    from academia.voice.tts import TextToSpeech

    stt = SpeechToText(settings.whisper_model, whisper_language(language))
    tts = TextToSpeech(
        piper_voice(language),
        Path(settings.voices_dir),
        length_scale=SLOW_SPEECH if slow else 1.0,
    )
    voice = VoiceIO(stt, tts)
    print("Cargando la voz (la primera vez descarga los modelos)...", flush=True)
    voice.load()
    return voice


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
    """Show (and with voice, say) one tutor reply. False if the model can't be reached."""
    try:
        reply = print_stream(chunks)
    except anthropic.APIConnectionError:
        print("\nERROR: no hay conexión con el modelo. ¿Está Ollama levantado?")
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
    """Read what the student types, or (with voice and an empty line) what they say."""
    text = read_line("Tú (Enter para hablar, o escribe): " if voice else "Tú: ")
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


def run_conversation(session: TutoringSession, voice: VoiceIO | None = None) -> bool:
    """Chat until the student types /salir. Returns False if the model can't be reached."""
    print(f"Comandos: {RESET_COMMAND} para empezar de cero, /salir para terminar.")
    if not run_turn(session.start(), voice):
        return False

    while True:
        try:
            user_text = read_student(voice)
        except (EOFError, KeyboardInterrupt):
            return True
        if not user_text:
            continue
        if user_text.lower() in EXIT_COMMANDS:
            return True
        if user_text.lower() == RESET_COMMAND:
            print("(Conversación reiniciada)")
            if not run_turn(session.restart_conversation(), voice):
                return False
            continue
        if not run_turn(session.send(user_text), voice):
            return False


def finish_conversation(session: TutoringSession, db_path: str) -> SessionReport | None:
    """Build the end-of-session report, show it, and save it (Markdown + database)."""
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
    try:
        with Database(db_path) as db:
            session_id = db.save_session(report)
        print(f"Sesión #{session_id} guardada en {db_path}")
    except sqlite3.Error as error:
        print(f"AVISO: no se pudo guardar la sesión en la base de datos: {error}")
    return report
