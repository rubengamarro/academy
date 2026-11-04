"""Chat with the conversation tutor in the terminal and get a report at the end.

Run:
    python scripts/chat.py --language English --level B1
    python scripts/chat.py --voice          # hablas por el micrófono y el tutor te contesta en voz
"""

import argparse
import sys

from academia.activities.conversation import (
    build_session,
    build_voice,
    finish_conversation,
    run_conversation,
)
from academia.agents.conversation import CEFR_LEVELS
from academia.config import load_settings
from academia.llm import LLMClient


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


def main() -> int:
    args = parse_args()
    settings = load_settings()
    session = build_session(LLMClient(settings), args.language, args.level, args.native_language)
    voice = build_voice(settings, args.language, args.slow) if args.voice else None

    print(f"Practicando {args.language} ({args.level}) con {settings.llm_model}.")
    if not run_conversation(session, voice):
        return 1
    if not args.no_report:
        finish_conversation(session, settings.db_path)
    print("\n¡Hasta la próxima!")
    return 0


if __name__ == "__main__":
    sys.exit(main())
