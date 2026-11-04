"""The academy's front door: talk to the head tutor (orchestrator), who decides what to do.

Run: python scripts/start.py --language English --level B1

(No se llama academia.py a propósito: Python buscaría `import academia` en
este archivo en vez de en el paquete.)
"""

import argparse
import sys
from typing import Any

import anthropic

from academia.agents.conversation import CEFR_LEVELS
from academia.agents.orchestrator import Orchestrator
from academia.config import load_settings
from academia.llm import LLMClient
from academia.taxonomy import load_error_taxonomy
from academia.tools import progress_tool

EXIT_COMMANDS = {"/salir", "/exit"}
# Algunas terminales de Windows cuelan este carácter invisible (BOM) al principio.
BOM = "\N{ZERO WIDTH NO-BREAK SPACE}"
GREETING = "¡Hola! Soy el tutor jefe de la academia. ¿Qué te apetece practicar hoy?"


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Habla con el tutor jefe de la academia.")
    parser.add_argument("--language", default="English", help="Idioma que practicas.")
    parser.add_argument("--level", default="B1", choices=CEFR_LEVELS, help="Tu nivel MCER.")
    parser.add_argument("--native-language", default="Spanish", help="Tu idioma.")
    return parser.parse_args()


def show_tool_call(name: str, arguments: dict[str, Any]) -> None:
    """Print each tool the orchestrator uses, so you can watch the agent loop."""
    args = ", ".join(f"{key}={value!r}" for key, value in arguments.items())
    print(f"   🔧 {name}({args})", flush=True)


def main() -> int:
    args = parse_args()
    settings = load_settings()
    labels = load_error_taxonomy().labels
    orchestrator = Orchestrator(
        LLMClient(settings),
        tools=[progress_tool(settings.db_path, args.language, labels)],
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
            text = input("Tú: ").strip().lstrip(BOM)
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
