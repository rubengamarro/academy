"""The academy's front door: talk to the head tutor (orchestrator), who decides what to do.

Run:
    python scripts/start.py --language English --level B1
    python scripts/start.py --voice          # las conversaciones serán por voz

(No se llama academia.py a propósito: Python buscaría `import academia` en
este archivo en vez de en el paquete.)
"""

import argparse
import sys
from functools import partial
from typing import Any

import anthropic

from academia.activities.conversation import build_voice
from academia.activities.terminal import EXIT_COMMANDS, read_line
from academia.agents.conversation import CEFR_LEVELS
from academia.agents.orchestrator import Orchestrator
from academia.config import load_settings
from academia.llm import LLMClient
from academia.tools import StudentProfile, academy_tools

GREETING = (
    "¡Hola! Soy el tutor jefe de la academia. Puedo proponerte una conversación, ejercicios "
    "de gramática o corregirte un writing de examen. ¿Qué te apetece practicar hoy?"
)
ACTIVITY_TOOLS = {"practice_conversation", "practice_grammar", "evaluate_writing"}


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Habla con el tutor jefe de la academia.")
    parser.add_argument("--language", default="English", help="Idioma que practicas.")
    parser.add_argument("--level", default="B1", choices=CEFR_LEVELS, help="Tu nivel MCER.")
    parser.add_argument("--native-language", default="Spanish", help="Tu idioma.")
    parser.add_argument("--voice", action="store_true", help="Conversaciones por voz.")
    parser.add_argument("--slow", action="store_true", help="Con --voice: el tutor habla despacio.")
    return parser.parse_args()


def show_tool_call(name: str, arguments: dict[str, Any]) -> None:
    """Print each tool the orchestrator uses, so you can watch the agent loop."""
    args = ", ".join(f"{key}={value!r}" for key, value in arguments.items())
    print(f"   🔧 {name}({args})", flush=True)
    if name in ACTIVITY_TOOLS:
        print("\n" + "─" * 20 + " Actividad (escribe /salir para volver) " + "─" * 20)


def main() -> int:
    args = parse_args()
    settings = load_settings()
    profile = StudentProfile(args.language, args.level, args.native_language)
    voice_factory = partial(build_voice, settings, args.language, args.slow) if args.voice else None
    orchestrator = Orchestrator(
        LLMClient(settings),
        tools=academy_tools(settings, profile, voice_factory),
        language=args.language,
        level=args.level,
        native_language=args.native_language,
        on_tool_call=show_tool_call,
    )

    print(
        f"Academia · {args.language} ({args.level}) · {settings.llm_model}. /salir para terminar."
    )
    print(f"\nTutor: {GREETING}\n")
    while True:
        try:
            text = read_line("Tú: ")
        except (EOFError, KeyboardInterrupt):
            break
        if not text:
            continue
        if text.lower() in EXIT_COMMANDS:
            break
        print("   (pensando...)", flush=True)
        try:
            answer = orchestrator.reply(text)
        except anthropic.APIConnectionError:
            print("ERROR: no hay conexión con el modelo. ¿Está Ollama levantado?")
            return 1
        except anthropic.APIError as error:
            print(f"ERROR de la API: {error}")
            continue
        print(f"\nTutor: {answer}\n")

    print("\n¡Hasta la próxima!")
    return 0


if __name__ == "__main__":
    sys.exit(main())
