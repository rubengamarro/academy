"""Tools the orchestrator can use. Each one wraps existing code (database, subagents...).

El modelo solo ve el nombre, la descripción y el esquema de cada herramienta.
La descripción es lo que le ayuda a decidir CUÁNDO usarla, así que conviene
escribirla pensando en él: qué hace, qué devuelve y para qué sirve.
"""

from typing import Any

from academia.agents.orchestrator import Tool
from academia.db import Database

NO_ARGUMENTS: dict[str, Any] = {"type": "object", "properties": {}}


def progress_tool(db_path: str, language: str, labels: dict[str, str]) -> Tool:
    """Read the student's progress from the database."""

    def get_progress(arguments: dict[str, Any]) -> dict[str, Any]:
        with Database(db_path) as db:
            progress = db.progress(language)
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
