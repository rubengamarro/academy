"""Writing activity: grade a text with an exam rubric and save the evaluation."""

import sqlite3
from datetime import datetime

import anthropic

from academia.agents.examiner import ExaminerAgent, WritingEvaluation
from academia.db import Database
from academia.report import render_evaluation, save_markdown
from academia.skills import SkillLibrary


def print_catalogue(library: SkillLibrary) -> None:
    """Show the cheap part of every skill: name + description."""
    print("Skills disponibles:\n")
    for skill in library.catalogue():
        print(f"- {skill.name}\n    {skill.description}")


def run_writing_evaluation(
    examiner: ExaminerAgent, exam: str, text: str, task: str, db_path: str
) -> WritingEvaluation | None:
    """Grade `text`, show the result and save it (Markdown + database). None on error."""
    print(f"Corrigiendo con {exam}. Puede tardar un par de minutos...")
    try:
        evaluation = examiner.evaluate(exam, text, task)
    except anthropic.APIConnectionError:
        print("ERROR: no hay conexión con el modelo. ¿Está Ollama levantado?")
        return None
    except (anthropic.APIError, ValueError) as error:
        print(f"ERROR al corregir: {error}")
        return None

    markdown = render_evaluation(evaluation)
    print("\n" + markdown)
    filename = f"{datetime.now():%Y-%m-%d_%H%M%S}_{exam}.md"
    print(f"Corrección guardada en {save_markdown(markdown, filename)}")
    try:
        with Database(db_path) as db:
            evaluation_id = db.save_evaluation(evaluation, text, task)
        print(f"Corrección #{evaluation_id} guardada en {db_path}")
    except sqlite3.Error as error:
        print(f"AVISO: no se pudo guardar en la base de datos: {error}")
    return evaluation
