"""Grammar activity: answer exercises about one error category and save the results."""

import sqlite3

import anthropic

from academia.activities.terminal import read_line
from academia.agents.grammar import Exercise, GrammarAgent
from academia.db import Database, GrammarAttempt

DEFAULT_CATEGORY = "verb_tense"


def choose_category(db: Database, language: str, category: str | None = None) -> str:
    """Use the category asked for, or the student's weakest one from the database."""
    if category:
        return category
    weakest = db.weakest_category(language)
    if weakest:
        print(f"Según tus sesiones, lo que más fallas es: {weakest}.")
        return weakest
    print(f"Aún no hay errores guardados. Practicamos {DEFAULT_CATEGORY}.")
    return DEFAULT_CATEGORY


def ask(exercise: Exercise, number: int, total: int) -> str | None:
    """Show one exercise and read a valid option. None if the student quits."""
    print(f"\n{number}/{total}. {exercise.sentence}")
    # Numeramos con 1, 2, 3 y no con a, b, c: una opción puede ser la palabra "a".
    for position, option in enumerate(exercise.options, start=1):
        print(f"   {position}) {option}")
    while True:
        try:
            given = read_line("Tu respuesta: ")
        except (EOFError, KeyboardInterrupt):
            return None
        option = exercise.resolve(given)
        if option:
            return option
        print("   Escribe el número (1, 2, 3...) o la respuesta.")


def run_grammar_practice(
    agent: GrammarAgent, db: Database, category: str, count: int = 5
) -> list[GrammarAttempt] | None:
    """Create exercises, ask them one by one and save the answers.

    Returns the attempts ([] if the student answered none), or None if the
    exercises could not be created.
    """
    label = agent.taxonomy.labels.get(category, category)
    student_errors = db.recent_errors(agent.language, category)
    print(f"Preparando {count} ejercicios de «{label}». Puede tardar un poco...")
    try:
        exercises = agent.create_exercises(category, count, student_errors)
    except anthropic.APIConnectionError:
        print("ERROR: no hay conexión con el modelo. ¿Está Ollama levantado?")
        return None
    except (anthropic.APIError, ValueError) as error:
        print(f"ERROR al crear los ejercicios: {error}")
        return None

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
                language=agent.language,
                level=agent.level,
                category=category,
                sentence=exercise.sentence,
                correct_answer=exercise.answer,
                given_answer=given,
                is_correct=correct,
            )
        )

    if not attempts:
        print("\nNo has respondido ningún ejercicio.")
        return attempts
    hits = sum(a.is_correct for a in attempts)
    print(f"\nResultado: {hits}/{len(attempts)} correctas.")
    try:
        db.save_grammar_attempts(attempts)
        print("Resultados guardados en la base de datos.")
    except sqlite3.Error as error:
        print(f"AVISO: no se pudieron guardar los resultados: {error}")
    return attempts
