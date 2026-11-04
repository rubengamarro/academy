"""Tests for the orchestrator's tools."""

from datetime import datetime
from pathlib import Path

from academia.agents.analyst import LanguageError
from academia.db import Database, GrammarAttempt
from academia.report import MessageAnalysis, SessionReport
from academia.tools import progress_tool


def test_get_progress_reads_the_database_with_readable_labels(tmp_path: Path) -> None:
    db_path = str(tmp_path / "test.db")
    with Database(db_path) as db:
        go = LanguageError("go", "went", "Pasado.", "verb_tense")
        db.save_session(
            SessionReport(
                language="English",
                level="B1",
                started_at=datetime(2026, 11, 4, 10),
                finished_at=datetime(2026, 11, 4, 10, 10),
                analyses=(MessageAnalysis("I go home", (go,)),),
                feedback=None,
            )
        )
        db.save_grammar_attempts(
            [GrammarAttempt("English", "B1", "verb_tense", "I ___.", "went", "went", True)]
        )
    tool = progress_tool(db_path, "English", {"verb_tense": "Tiempo verbal"})

    result = tool.handler({})

    assert tool.name == "get_progress"
    assert result["conversation_sessions"] == 1
    assert result["errors_by_category"] == {"Tiempo verbal (verb_tense)": 1}
    assert result["grammar_exercises"] == {"Tiempo verbal (verb_tense)": "1/1 correct"}
    assert result["writing_evaluations"] == []
