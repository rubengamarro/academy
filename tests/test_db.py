"""Tests for the SQLite database (in memory, so nothing is written to disk)."""

import json
from collections.abc import Iterator
from datetime import datetime

import pytest

from academia.agents.analyst import Feedback, LanguageError
from academia.agents.examiner import CriterionResult, WritingEvaluation
from academia.db import Database, GrammarAttempt
from academia.report import MessageAnalysis, SessionReport


@pytest.fixture
def db() -> Iterator[Database]:
    with Database(":memory:") as database:
        yield database


def make_report(language: str = "English", *errors: LanguageError) -> SessionReport:
    return SessionReport(
        language=language,
        level="B1",
        started_at=datetime(2026, 11, 4, 10, 0),
        finished_at=datetime(2026, 11, 4, 10, 10),
        analyses=(
            MessageAnalysis("message with errors", tuple(errors)),
            MessageAnalysis("correct message", ()),
        ),
        feedback=Feedback("Bien.", (), ()),
    )


def tense(original: str) -> LanguageError:
    return LanguageError(original, "went", "Pasado.", "verb_tense")


ARTICLE = LanguageError("the pizza", "pizza", "Sin artículo.", "article")
OTHER = LanguageError("x", "y", "Otro.", "other")


def test_save_session_stores_messages_and_errors(db: Database) -> None:
    session_id = db.save_session(make_report("English", tense("go"), ARTICLE))

    assert session_id == 1
    messages = db.connection.execute("SELECT text FROM messages ORDER BY position").fetchall()
    assert [m["text"] for m in messages] == ["message with errors", "correct message"]
    assert db.connection.execute("SELECT COUNT(*) FROM errors").fetchone()[0] == 2


def test_error_counts_are_per_language_and_sorted(db: Database) -> None:
    db.save_session(make_report("English", tense("go"), tense("eat"), ARTICLE))
    db.save_session(make_report("French", ARTICLE))

    assert db.error_counts("english") == {"verb_tense": 2, "article": 1}
    assert db.error_counts("French") == {"article": 1}


def test_weakest_category_ignores_other(db: Database) -> None:
    assert db.weakest_category("English") is None

    db.save_session(make_report("English", OTHER, OTHER, ARTICLE))

    assert db.weakest_category("English") == "article"


def test_recent_errors_newest_first(db: Database) -> None:
    db.save_session(make_report("English", tense("go")))
    db.save_session(make_report("English", tense("eat"), ARTICLE))

    errors = db.recent_errors("English", "verb_tense", limit=5)

    assert [e.original for e in errors] == ["eat", "go"]


def test_grammar_stats(db: Database) -> None:
    def attempt(category: str, correct: bool) -> GrammarAttempt:
        return GrammarAttempt("English", "B1", category, "I ___ home.", "went", "go", correct)

    db.save_grammar_attempts(
        [attempt("verb_tense", True), attempt("verb_tense", False), attempt("article", True)]
    )

    assert db.grammar_stats("English") == {"verb_tense": (1, 2), "article": (1, 1)}


def test_save_evaluation_and_progress(db: Database) -> None:
    evaluation = WritingEvaluation(
        exam="Cambridge B2 First — Writing",
        word_count=150,
        word_limit="140-190 words",
        within_word_limit=True,
        criteria=(CriterionResult("content", "Contenido", 3, 5, "Bien."),),
        final_score=12.0,
        max_final_score=20.0,
        summary="Correcto.",
        improvements=(),
    )
    db.save_evaluation(evaluation, text="My essay", task="Write an essay")
    db.save_session(make_report("English", tense("go")))

    progress = db.progress("English")

    assert progress.sessions == 1
    assert progress.messages == 2
    assert progress.errors_by_category == {"verb_tense": 1}
    assert progress.evaluations[0].final_score == 12.0
    stored = db.connection.execute("SELECT criteria_json FROM writing_evaluations").fetchone()
    assert json.loads(stored[0])[0]["label"] == "Contenido"
