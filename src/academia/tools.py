"""Tools the orchestrator can use. Each one wraps existing code (database, subagents...).

El modelo solo ve el nombre, la descripción y el esquema de cada herramienta.
La descripción es lo que le ayuda a decidir CUÁNDO usarla, así que conviene
escribirla pensando en él: qué hace, qué devuelve y para qué sirve.

Las herramientas de actividades (conversación, gramática, writing) son la
"delegación": el orquestador le pasa el control a un subagente, el alumno
practica con él y, al terminar, la herramienta devuelve un resumen corto
para que el orquestador lo comente.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import TYPE_CHECKING, Any

from academia.activities.conversation import build_session, finish_conversation, run_conversation
from academia.activities.grammar import choose_category, run_grammar_practice
from academia.activities.writing import run_writing_evaluation
from academia.agents.examiner import ExaminerAgent
from academia.agents.grammar import GrammarAgent
from academia.agents.orchestrator import Tool
from academia.config import Settings
from academia.db import Database
from academia.llm import LLMClient
from academia.rubric import EXAM_SKILL_PREFIX
from academia.skills import SkillLibrary
from academia.taxonomy import ErrorTaxonomy, load_error_taxonomy

if TYPE_CHECKING:
    from academia.voice.io import VoiceIO

NO_ARGUMENTS: dict[str, Any] = {"type": "object", "properties": {}}
MAX_EXERCISES = 10


@dataclass(frozen=True)
class StudentProfile:
    language: str = "English"
    level: str = "B1"
    native_language: str = "Spanish"


# --- Consultar ---------------------------------------------------------------------


def progress_tool(
    db_path: str, language: str, labels: dict[str, str], profile_id: int | None = None
) -> Tool:
    """Read the student's progress from the database (only theirs if there is a profile)."""

    def get_progress(arguments: dict[str, Any]) -> dict[str, Any]:
        with Database(db_path) as db:
            progress = db.progress(language, profile_id)
        return {
            "language": progress.language,
            "conversation_sessions": progress.sessions,
            "messages_written": progress.messages,
            # categoría -> número de errores, de más a menos frecuente
            "errors_by_category": {
                f"{labels.get(code, code)} ({code})": count
                for code, count in progress.errors_by_category.items()
            },
            "grammar_exercises": {
                f"{labels.get(code, code)} ({code})": f"{correct}/{total} correct"
                for code, (correct, total) in progress.grammar_by_category.items()
            },
            "writing_evaluations": [
                f"{e.created_at:%Y-%m-%d} {e.exam}: {e.final_score:g}/{e.max_final_score:g}"
                for e in progress.evaluations
            ],
        }

    return Tool(
        name="get_progress",
        description=(
            "Get the student's learning history: number of conversation sessions, their "
            "mistakes grouped by category (most frequent first), grammar exercise scores and "
            "writing exam marks. Use it before recommending what to practise."
        ),
        input_schema=NO_ARGUMENTS,
        handler=get_progress,
    )


def exam_list_tool(library: SkillLibrary) -> Tool:
    """Show the catalogue of exam skills (only name + description: progressive disclosure)."""

    def list_exams(arguments: dict[str, Any]) -> list[dict[str, str]]:
        return [
            {"exam": skill.name, "description": skill.description}
            for skill in library.catalogue()
            if skill.name.startswith(EXAM_SKILL_PREFIX)
        ]

    return Tool(
        name="list_exams",
        description="List the exams whose writing tasks can be graded, with a description.",
        input_schema=NO_ARGUMENTS,
        handler=list_exams,
    )


# --- Delegar en subagentes (actividades) -------------------------------------------


def grammar_tool(llm: Any, db_path: str, profile: StudentProfile, taxonomy: ErrorTaxonomy) -> Tool:
    """Start the grammar subagent: exercises about one error category."""

    def practice_grammar(arguments: dict[str, Any]) -> dict[str, Any]:
        category = arguments.get("category") or None
        if category and category not in taxonomy.codes:
            raise ValueError(f"Unknown category {category!r}.")
        count = min(max(int(arguments.get("count") or 5), 1), MAX_EXERCISES)
        agent = GrammarAgent(
            llm,
            language=profile.language,
            level=profile.level,
            native_language=profile.native_language,
            taxonomy=taxonomy,
        )
        with Database(db_path) as db:
            category = choose_category(db, profile.language, category)
            attempts = run_grammar_practice(agent, db, category, count)
        if attempts is None:
            raise RuntimeError("The grammar exercises could not be created.")
        return {
            "activity": "grammar",
            "category": f"{taxonomy.labels.get(category, category)} ({category})",
            "answered": len(attempts),
            "correct": sum(a.is_correct for a in attempts),
            "wrong_answers": [
                f"{a.sentence} -> correct: {a.correct_answer}, student: {a.given_answer}"
                for a in attempts
                if not a.is_correct
            ],
        }

    return Tool(
        name="practice_grammar",
        description=(
            "Start an interactive grammar practice: multiple-choice exercises about one type "
            "of mistake. Without a category, it picks the student's weakest one. Returns the "
            "score when the student finishes."
        ),
        input_schema={
            "type": "object",
            "properties": {
                "category": {
                    "type": "string",
                    "enum": taxonomy.codes,
                    "description": "Type of mistake to practise. Omit to use the weakest one.",
                },
                "count": {
                    "type": "integer",
                    "minimum": 1,
                    "maximum": MAX_EXERCISES,
                    "description": "Number of exercises (default 5).",
                },
            },
        },
        handler=practice_grammar,
    )


def conversation_tool(
    llm: Any,
    db_path: str,
    profile: StudentProfile,
    labels: dict[str, str],
    voice_factory: Callable[[], VoiceIO] | None = None,
) -> Tool:
    """Start the conversation subagent (+ the analyst's report when it ends)."""
    voices: list[VoiceIO] = []  # la voz tarda en cargar: la creamos una vez y la reutilizamos

    def practice_conversation(arguments: dict[str, Any]) -> dict[str, Any]:
        voice = None
        if voice_factory:
            if not voices:
                voices.append(voice_factory())
            voice = voices[0]
        session = build_session(llm, profile.language, profile.level, profile.native_language)
        if not run_conversation(session, voice):
            raise ConnectionError("The language model could not be reached.")
        report = finish_conversation(session, db_path)
        if report is None:
            return {"activity": "conversation", "messages": 0}
        return {
            "activity": "conversation",
            "messages": report.total_messages,
            "errors": len(report.errors),
            "errors_by_category": {
                labels.get(code, code): count for code, count in report.errors_by_category.items()
            },
            "feedback": report.feedback.summary if report.feedback else "",
        }

    return Tool(
        name="practice_conversation",
        description=(
            f"Start a free conversation in {profile.language} with the conversation tutor. "
            "When the student ends it, the analyst reviews their messages. Returns the number "
            "of messages and mistakes found."
        ),
        input_schema=NO_ARGUMENTS,
        handler=practice_conversation,
    )


def writing_tool(llm: Any, db_path: str, profile: StudentProfile, library: SkillLibrary) -> Tool:
    """Start the examiner subagent on a text file."""
    exams = [s.name for s in library.catalogue() if s.name.startswith(EXAM_SKILL_PREFIX)]

    def evaluate_writing(arguments: dict[str, Any]) -> dict[str, Any]:
        exam = str(arguments.get("exam", ""))
        if exam not in exams:
            raise ValueError(f"Unknown exam {exam!r}. Use list_exams.")
        path = Path(str(arguments.get("file_path", ""))).expanduser()
        if not path.is_file():
            raise FileNotFoundError(f"There is no file at {path}. Ask the student for the path.")
        task_path = arguments.get("task_file_path")
        task = Path(task_path).read_text(encoding="utf-8") if task_path else ""
        examiner = ExaminerAgent(llm, profile.native_language, library)
        evaluation = run_writing_evaluation(
            examiner, exam, path.read_text(encoding="utf-8"), task, db_path
        )
        if evaluation is None:
            raise RuntimeError("The text could not be graded.")
        return {
            "activity": "writing",
            "exam": evaluation.exam,
            "score": f"{evaluation.final_score:g}/{evaluation.max_final_score:g}",
            "criteria": {c.label: f"{c.score}/{c.max_score}" for c in evaluation.criteria},
            "within_word_limit": evaluation.within_word_limit,
            "summary": evaluation.summary,
        }

    return Tool(
        name="evaluate_writing",
        description=(
            "Grade a text file written by the student with the rubric of an exam (see "
            "list_exams). Needs the path of the text file. Returns the mark per criterion."
        ),
        input_schema={
            "type": "object",
            "properties": {
                "exam": {"type": "string", "enum": exams},
                "file_path": {"type": "string", "description": "Path of the student's text."},
                "task_file_path": {
                    "type": "string",
                    "description": "Optional path of a file with the task instructions.",
                },
            },
            "required": ["exam", "file_path"],
        },
        handler=evaluate_writing,
    )


# --- Todo junto --------------------------------------------------------------------


def academy_tools(
    settings: Settings,
    profile: StudentProfile,
    voice_factory: Callable[[], VoiceIO] | None = None,
) -> list[Tool]:
    """Every tool the orchestrator gets, wired to real models and the real database."""
    taxonomy = load_error_taxonomy()
    library = SkillLibrary()
    chat_llm = LLMClient(settings)
    long_llm = LLMClient(settings, max_tokens=2048)  # ejercicios y correcciones son más largos
    return [
        progress_tool(settings.db_path, profile.language, taxonomy.labels),
        exam_list_tool(library),
        grammar_tool(long_llm, settings.db_path, profile, taxonomy),
        conversation_tool(chat_llm, settings.db_path, profile, taxonomy.labels, voice_factory),
        writing_tool(long_llm, settings.db_path, profile, library),
    ]
