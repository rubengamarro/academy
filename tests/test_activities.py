"""Tests for the interactive activities, typing the student's answers with a fake input()."""

import builtins
import random
from collections.abc import Callable
from pathlib import Path

import pytest
from fakes import FakeLLM

from academia.activities.conversation import build_session, finish_conversation, run_conversation
from academia.activities.grammar import choose_category, run_grammar_practice
from academia.activities.terminal import BOM, read_line
from academia.activities.writing import run_writing_evaluation
from academia.agents.examiner import ExaminerAgent
from academia.agents.grammar import GrammarAgent
from academia.db import Database


def type_answers(monkeypatch: pytest.MonkeyPatch, *answers: str) -> list[str]:
    """Make input() return `answers` one by one, then behave like Ctrl+D (EOFError)."""
    pending = list(answers)
    prompts: list[str] = []

    def fake_input(prompt: str = "") -> str:
        prompts.append(prompt)
        if not pending:
            raise EOFError
        return pending.pop(0)

    monkeypatch.setattr(builtins, "input", fake_input)
    return prompts


@pytest.fixture
def in_tmp_dir(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    # Los informes se guardan en reports/ relativo al directorio actual: lo aislamos.
    monkeypatch.chdir(tmp_path)
    return tmp_path


def test_read_line_strips_spaces_and_bom(monkeypatch: pytest.MonkeyPatch) -> None:
    type_answers(monkeypatch, f"{BOM}  hola  ")

    assert read_line("> ") == "hola"


# --- Conversación ------------------------------------------------------------------


def test_conversation_runs_until_exit(monkeypatch: pytest.MonkeyPatch) -> None:
    session = build_session(FakeLLM(), "English", "B1", "Spanish")
    type_answers(monkeypatch, "Hi!", "", "/reiniciar", "Again", "/salir", "never read")

    assert run_conversation(session) is True
    assert [t.student_text for t in session.turns] == ["Hi!", "Again"]


def test_conversation_reports_unreachable_model(monkeypatch: pytest.MonkeyPatch) -> None:
    import anthropic

    # El SDK de Anthropic usa httpx2 por debajo; lo necesitamos para crear el error.
    httpx2 = pytest.importorskip("httpx2")
    llm = FakeLLM()

    def no_connection(*args: object, **kwargs: object) -> None:
        raise anthropic.APIConnectionError(request=httpx2.Request("POST", "http://localhost"))

    llm.stream = no_connection  # type: ignore[method-assign]
    type_answers(monkeypatch)

    assert run_conversation(build_session(llm, "English", "B1", "Spanish")) is False


def test_finish_conversation_saves_the_report(in_tmp_dir: Path) -> None:
    error = {"original": "go", "correction": "went", "explanation": "x", "category": "verb_tense"}
    feedback = {"summary": "Bien.", "strengths": [], "tips": []}
    llm = FakeLLM(tool_results=[{"errors": [error]}, feedback])
    session = build_session(llm, "English", "B1", "Spanish")
    list(session.send("I go"))
    db_path = str(in_tmp_dir / "test.db")

    report = finish_conversation(session, db_path)

    assert report is not None and len(report.errors) == 1
    assert list((in_tmp_dir / "reports").glob("*.md"))
    with Database(db_path) as db:
        assert db.error_counts("English") == {"verb_tense": 1}


def test_finish_without_messages_gives_no_report(in_tmp_dir: Path) -> None:
    session = build_session(FakeLLM(), "English", "B1", "Spanish")

    assert finish_conversation(session, str(in_tmp_dir / "test.db")) is None


# --- Gramática ---------------------------------------------------------------------


def exercises(*answers: str) -> dict[str, object]:
    return {
        "exercises": [
            {
                "sentence": f"I ___ home {n}.",
                "options": ["went", "go"],
                "answer": answer,
                "explanation": "Pasado.",
            }
            for n, answer in enumerate(answers)
        ]
    }


def grammar_agent(*results: object) -> GrammarAgent:
    return GrammarAgent(FakeLLM(tool_results=list(results)), rng=random.Random(0))


def test_grammar_practice_asks_checks_and_saves(monkeypatch: pytest.MonkeyPatch) -> None:
    agent = grammar_agent(exercises("went", "went"))
    with Database(":memory:") as db:
        # "zzz" no es una opción válida: se vuelve a preguntar.
        type_answers(monkeypatch, "zzz", "went", "go")

        attempts = run_grammar_practice(agent, db, "verb_tense", count=2)

        assert attempts is not None
        assert [a.is_correct for a in attempts] == [True, False]
        assert db.grammar_stats("English") == {"verb_tense": (1, 2)}


def test_grammar_practice_stops_when_the_student_quits(monkeypatch: pytest.MonkeyPatch) -> None:
    agent = grammar_agent(exercises("went", "went", "went"))
    with Database(":memory:") as db:
        type_answers(monkeypatch, "went")  # luego EOF (Ctrl+D)

        attempts = run_grammar_practice(agent, db, "verb_tense", count=3)

        assert attempts is not None and len(attempts) == 1


def test_grammar_practice_returns_none_if_no_exercises() -> None:
    agent = grammar_agent({"exercises": []})
    with Database(":memory:") as db:
        assert run_grammar_practice(agent, db, "verb_tense") is None


def test_choose_category_prefers_argument_then_database_then_default() -> None:
    with Database(":memory:") as db:
        assert choose_category(db, "English", "article") == "article"
        assert choose_category(db, "English") == "verb_tense"  # base vacía -> por defecto


# --- Writing -----------------------------------------------------------------------


def b2_marks() -> dict[str, object]:
    criteria = ["content", "communicative_achievement", "organisation", "language"]
    marks: dict[str, object] = {c: {"comment": "Bien.", "score": 3} for c in criteria}
    return {**marks, "summary": "Correcto.", "improvements": []}


def test_writing_evaluation_shows_and_saves(in_tmp_dir: Path) -> None:
    examiner = ExaminerAgent(FakeLLM(tool_results=[b2_marks()]))
    db_path = str(in_tmp_dir / "test.db")

    evaluation = run_writing_evaluation(examiner, "exam-b2-first-writing", "My text.", "", db_path)

    assert evaluation is not None and evaluation.final_score == 12
    with Database(db_path) as db:
        assert db.recent_evaluations()[0].final_score == 12


def test_writing_evaluation_returns_none_on_bad_output(in_tmp_dir: Path) -> None:
    examiner = ExaminerAgent(FakeLLM(tool_results=[{}]))  # sin notas -> ValueError

    run: Callable[[], object] = lambda: run_writing_evaluation(  # noqa: E731
        examiner, "exam-b2-first-writing", "text", "", str(in_tmp_dir / "test.db")
    )
    assert run() is None
