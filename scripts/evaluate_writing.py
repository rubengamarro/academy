"""Grade a piece of writing with an exam rubric skill.

Run:
    python scripts/evaluate_writing.py --list
    python scripts/evaluate_writing.py examples/b2_essay.txt --exam exam-b2-first-writing \
        --task-file examples/b2_essay_task.txt
"""

import argparse
import sqlite3
import sys
from datetime import datetime
from pathlib import Path

import anthropic

from academia.agents.examiner import ExaminerAgent
from academia.config import load_settings
from academia.db import Database
from academia.llm import LLMClient
from academia.report import render_evaluation, save_markdown
from academia.rubric import exam_skill_names
from academia.skills import SkillLibrary


def parse_args(exams: list[str]) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Corrige un writing con la rúbrica de un examen.")
    parser.add_argument("text_file", nargs="?", type=Path, help="Archivo con el texto a corregir.")
    parser.add_argument("--exam", choices=exams, help="Skill del examen.")
    parser.add_argument("--task-file", type=Path, help="Archivo con el enunciado de la tarea.")
    parser.add_argument("--native-language", default="Spanish", help="Idioma de los comentarios.")
    parser.add_argument("--list", action="store_true", help="Muestra las skills disponibles.")
    args = parser.parse_args()
    if not args.list and (args.text_file is None or args.exam is None):
        parser.error("indica el archivo de texto y --exam (o usa --list)")
    return args


def print_catalogue(library: SkillLibrary) -> None:
    """Show the cheap part of every skill: name + description."""
    print("Skills disponibles:\n")
    for skill in library.catalogue():
        print(f"- {skill.name}\n    {skill.description}")


def main() -> int:
    library = SkillLibrary()
    args = parse_args(exam_skill_names(library))
    if args.list:
        print_catalogue(library)
        return 0

    text = args.text_file.read_text(encoding="utf-8")
    task = args.task_file.read_text(encoding="utf-8") if args.task_file else ""
    settings = load_settings()
    examiner = ExaminerAgent(LLMClient(settings, max_tokens=2048), args.native_language)

    print(f"Corrigiendo {args.text_file} con {args.exam}. Puede tardar un par de minutos...")
    try:
        evaluation = examiner.evaluate(args.exam, text, task)
    except anthropic.APIConnectionError:
        print(
            "ERROR: no hay conexión con el modelo. ¿Está Ollama levantado? (docker compose up -d)"
        )
        return 1
    except (anthropic.APIError, ValueError) as error:
        print(f"ERROR al corregir: {error}")
        return 1

    markdown = render_evaluation(evaluation)
    print("\n" + markdown)
    filename = f"{datetime.now():%Y-%m-%d_%H%M%S}_{args.exam}.md"
    print(f"Corrección guardada en {save_markdown(markdown, filename)}")
    try:
        with Database(settings.db_path) as db:
            evaluation_id = db.save_evaluation(evaluation, text, task)
        print(f"Corrección #{evaluation_id} guardada en {settings.db_path}")
    except sqlite3.Error as error:
        print(f"AVISO: no se pudo guardar en la base de datos: {error}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
