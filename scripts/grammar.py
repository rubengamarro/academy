"""Practise grammar with exercises about your most frequent mistakes.

Run:
    python scripts/grammar.py                       # elige tu punto débil automáticamente
    python scripts/grammar.py --category article    # o una categoría concreta
"""

import argparse
import sys

from academia.activities.grammar import choose_category, run_grammar_practice
from academia.agents.conversation import CEFR_LEVELS
from academia.agents.grammar import GrammarAgent
from academia.config import load_settings
from academia.db import Database
from academia.llm import LLMClient
from academia.taxonomy import load_error_taxonomy


def parse_args(categories: list[str]) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Ejercicios de gramática a tu medida.")
    parser.add_argument("--language", default="English", help="Idioma a practicar.")
    parser.add_argument("--level", default="B1", choices=CEFR_LEVELS, help="Nivel MCER.")
    parser.add_argument("--native-language", default="Spanish", help="Idioma de las explicaciones.")
    parser.add_argument("--category", choices=categories, help="Tipo de error a practicar.")
    parser.add_argument("--count", type=int, default=5, help="Número de ejercicios.")
    return parser.parse_args()


def main() -> int:
    taxonomy = load_error_taxonomy()
    args = parse_args(taxonomy.codes)
    settings = load_settings()
    agent = GrammarAgent(
        LLMClient(settings, max_tokens=2048),
        language=args.language,
        level=args.level,
        native_language=args.native_language,
        taxonomy=taxonomy,
    )
    with Database(settings.db_path) as db:
        category = choose_category(db, args.language, args.category)
        attempts = run_grammar_practice(agent, db, category, args.count)
    return 0 if attempts is not None else 1


if __name__ == "__main__":
    sys.exit(main())
