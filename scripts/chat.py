"""Chat with the conversation tutor in the terminal.

Run: python scripts/chat.py --language English --level B1
"""

import argparse
import sys
from collections.abc import Iterator

import anthropic

from academia.agents.conversation import CEFR_LEVELS, ConversationAgent
from academia.config import load_settings
from academia.llm import LLMClient

EXIT_COMMANDS = {"/salir", "/exit"}
RESET_COMMAND = "/reiniciar"


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Conversa con el tutor de idiomas.")
    parser.add_argument("--language", default="English", help="Idioma a practicar.")
    parser.add_argument("--level", default="B1", choices=CEFR_LEVELS, help="Nivel MCER.")
    return parser.parse_args()


def print_stream(chunks: Iterator[str]) -> None:
    """Print the tutor's reply as it arrives."""
    print("\nTutor: ", end="", flush=True)
    for chunk in chunks:
        print(chunk, end="", flush=True)
    print("\n")


def run_turn(chunks: Iterator[str]) -> bool:
    """Show one tutor reply. Returns False if the model can't be reached."""
    try:
        print_stream(chunks)
    except anthropic.APIConnectionError:
        print(
            "\nERROR: no hay conexión con el modelo. ¿Está Ollama levantado? (docker compose up -d)"
        )
        return False
    except anthropic.APIError as error:
        print(f"\nERROR de la API: {error}")
    return True


def main() -> int:
    args = parse_args()
    settings = load_settings()
    agent = ConversationAgent(LLMClient(settings), language=args.language, level=args.level)

    print(f"Practicando {args.language} ({args.level}) con {settings.llm_model}.")
    print(f"Comandos: {RESET_COMMAND} para empezar de cero, /salir para terminar.")

    if not run_turn(agent.start()):
        return 1

    while True:
        try:
            user_text = input("Tú: ").strip()
        except (EOFError, KeyboardInterrupt):
            break
        if not user_text:
            continue
        if user_text.lower() in EXIT_COMMANDS:
            break
        if user_text.lower() == RESET_COMMAND:
            agent.reset()
            print("(Conversación reiniciada)")
            if not run_turn(agent.start()):
                return 1
            continue
        if not run_turn(agent.reply(user_text)):
            return 1

    print("\n¡Hasta la próxima!")
    return 0


if __name__ == "__main__":
    sys.exit(main())
