"""Tests for the orchestrator's tools (fake models, fake keyboard, temporary database)."""

import builtins
from datetime import datetime
from pathlib import Path

import pytest
from fakes import FakeLLM

from academia.agents.analyst import LanguageError
from academia.db import Database, GrammarAttempt
from academia.report import MessageAnalysis, SessionReport
from academia.skills import SkillLibrary
from academia.taxonomy import load_error_taxonomy
from academia.tools import (
    StudentProfile,
    conversation_tool,
    exam_list_tool,
    grammar_tool,
    progress_tool,
    writing_tool,
)

PROFILE = StudentProfile("English", "B1", "Spanish")


def type_answers(monkeypatch: pytest.MonkeyPatch, *answers: str) -> None:
    pending = list(answers)

    def fake_input(prompt: str = "") -> str:
        if not pending:
            raise EOFError
        return pending.pop(0)

    monkeypatch.setattr(builtins, "input", fake_input)


@pytest.fixture
def workdir(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    monkeypatch.chdir(tmp_path)  # los informes van a reports/ del directorio actual
    return tmp_path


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


def test_list_exams_shows_only_exam_skills() -> None:
    exams = exam_list_tool(SkillLibrary()).handler({})

    names = [e["exam"] for e in exams]
    assert "exam-b2-first-writing" in names
    assert "error-taxonomy" not in names
    assert all(e["description"] for e in exams)


def test_practice_grammar_runs_the_activity_and_summarises(
    workdir: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    exercises = {
        "exercises": [
            {"sentence": "A ___ cat.", "options": ["a", "an"], "answer": "a", "explanation": ""},
            {
                "sentence": "An ___ egg.",
                "options": ["old", "new"],
                "answer": "old",
                "explanation": "",
            },
        ]
    }
    llm = FakeLLM(tool_results=[exercises])
    tool = grammar_tool(llm, str(workdir / "test.db"), PROFILE, load_error_taxonomy())
    type_answers(monkeypatch, "a", "new")

    result = tool.handler({"category": "article", "count": 2})

    assert result["category"] == "Artículos (article)"
    assert (result["answered"], result["correct"]) == (2, 1)
    assert result["wrong_answers"] == ["An ___ egg. -> correct: old, student: new"]


def test_practice_grammar_rejects_unknown_category(workdir: Path) -> None:
    tool = grammar_tool(FakeLLM(), str(workdir / "test.db"), PROFILE, load_error_taxonomy())

    with pytest.raises(ValueError):
        tool.handler({"category": "made_up"})


def test_practice_conversation_runs_chat_and_report(
    workdir: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    error = {"original": "go", "correction": "went", "explanation": "x", "category": "verb_tense"}
    feedback = {"summary": "Buen trabajo.", "strengths": [], "tips": []}
    llm = FakeLLM(tool_results=[{"errors": [error]}, feedback])
    labels = {"verb_tense": "Tiempo verbal"}
    tool = conversation_tool(llm, str(workdir / "test.db"), PROFILE, labels)
    type_answers(monkeypatch, "Yesterday I go home.", "/salir")

    result = tool.handler({})

    assert result == {
        "activity": "conversation",
        "messages": 1,
        "errors": 1,
        "errors_by_category": {"Tiempo verbal": 1},
        "feedback": "Buen trabajo.",
    }


def test_practice_conversation_without_messages(
    workdir: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    tool = conversation_tool(FakeLLM(), str(workdir / "test.db"), PROFILE, {})
    type_answers(monkeypatch, "/salir")

    assert tool.handler({}) == {"activity": "conversation", "messages": 0}


def test_evaluate_writing_grades_a_file(workdir: Path) -> None:
    criteria = ["content", "communicative_achievement", "organisation", "language"]
    marks: dict[str, object] = {c: {"comment": "Bien.", "score": 4} for c in criteria}
    llm = FakeLLM(tool_results=[{**marks, "summary": "Muy bien.", "improvements": []}])
    essay = workdir / "essay.txt"
    essay.write_text("My essay about phones.", encoding="utf-8")
    tool = writing_tool(llm, str(workdir / "test.db"), PROFILE, SkillLibrary())

    result = tool.handler({"exam": "exam-b2-first-writing", "file_path": str(essay)})

    assert result["score"] == "16/20"
    assert result["criteria"]["Contenido"] == "4/5"
    assert result["within_word_limit"] is False


def test_evaluate_writing_needs_an_existing_file(workdir: Path) -> None:
    tool = writing_tool(FakeLLM(), str(workdir / "test.db"), PROFILE, SkillLibrary())

    with pytest.raises(FileNotFoundError):
        tool.handler({"exam": "exam-b2-first-writing", "file_path": "missing.txt"})
    with pytest.raises(ValueError):
        tool.handler({"exam": "exam-made-up", "file_path": "missing.txt"})
