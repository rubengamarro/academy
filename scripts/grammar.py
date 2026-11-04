"""Practise grammar with exercises about your most frequent mistakes.

Run:
    python scripts/grammar.py                       # elige tu punto débil automáticamente
    python scripts/grammar.py --category article    # o una categoría concreta
"""

import argparse
import sqlite3
import sys

import anthropic

from academia.agents.conversation import CEFR_LEVELS
from academia.agents.grammar import OPTION_LETTERS, Exercise, GrammarAgent
from academia.config import load_settings
from academia.db import Database, GrammarAttempt
from academia.llm import LLMClient
from academia.taxonomy import load_error_taxonomy

DEFAULT_CATEGORY = "verb_tense"


def parse_args(categories: list[str]) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Ejercicios de gramática a tu medida.")
    parser.add_argument("--language", default="English", help="Idioma a practicar.")
    parser.add_argument("--level", default="B1", choices=CEFR_LEVELS, help="Nivel MCER.")
    parser.add_argument("--native-language", default="Spanish", help="Idioma de las explicaciones.")
    parser.add_argument("--category", choices=categories, help="Tipo de error a practicar.")
    parser.add_argument("--count", type=int, default=5, help="Número de ejercicios.")
    return parser.parse_args()


def choose_category(args: argparse.Namespace, db: Database) -> str:
    """Use the category asked for, or the student's weakest one from the database."""
    if args.category:
        return args.category
    weakest = db.weakest_category(args.language)
    if weakest:
        print(f"Según tus sesiones, lo que más fallas es: {weakest}.")
        return weakest
    print(f"Aún no hay errores guardados. Practicamos {DEFAULT_CATEGORY} (usa --category).")
    return DEFAULT_CATEGORY


def ask(exercise: Exercise, number: int, total: int) -> str | None:
    """Show one exercise and read a valid option. None if the student quits."""
    print(f"\n{number}/{total}. {exercise.sentence}")
    for letter, option in zip(OPTION_LETTERS, exercise.options, strict=False):
        print(f"   {letter}) {option}")
    while True:
        try:
            # lstrip("\ufeff"): algunas terminales de Windows cuelan un BOM invisible.
            given = input("Tu respuesta: ").lstrip("\ufeff")
        except (EOFError, KeyboardInterrupt):
            return None
        option = exercise.resolve(given)
        if option:
            return option
        print("   Escribe la letra (a, b, c...) o la respuesta.")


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
        category = choose_category(args, db)
        label = taxonomy.labels.get(category, category)
        student_errors = db.recent_errors(args.language, category)

        print(f"Preparando {args.count} ejercicios de «{label}». Puede tardar un poco...")
        try:
            exercises = agent.create_exercises(category, args.count, student_errors)
        except anthropic.APIConnectionError:
            print("ERROR: no hay conexión con el modelo. ¿Está Ollama levantado?")
            return 1
        except (anthropic.APIError, ValueError) as error:
            print(f"ERROR al crear los ejercicios: {error}")
            return 1

        attempts: list[GrammarAttempt] = []
        for number, exercise in enumerate(exercises, start=1):
            given = ask(exercise, number, len(exercises))
            if given is None:
                break
            correct = exercise.is_correct(given)
            print("   ✓ ¡Correcto!" if correct else f"   ✗ La respuesta era: {exercise.answer}")
            if exercise.explanation:
                print(f"   {exercise.explanation}")
            attempts.append(
                GrammarAttempt(
                    language=args.language,
                    level=args.level,
                    category=category,
                    sentence=exercise.sentence,
                    correct_answer=exercise.answer,
                    given_answer=given,
                    is_correct=correct,
                )
            )

        if not attempts:
            print("\nNo has respondido ningún ejercicio.")
            return 0
        hits = sum(a.is_correct for a in attempts)
        print(f"\nResultado: {hits}/{len(attempts)} correctas.")
        try:
            db.save_grammar_attempts(attempts)
            print(f"Resultados guardados en {settings.db_path}")
        except sqlite3.Error as error:
            print(f"AVISO: no se pudieron guardar los resultados: {error}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
