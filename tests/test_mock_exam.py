"""Tests for the mock exam subagent (fake model)."""

import random

import pytest
from fakes import FakeLLM

from academia.agents.mock_exam import MockExamAgent


def gap(sentence: str, answer: str, options: list[str]) -> dict[str, object]:
    return {
        "full_sentence": sentence.replace("___", answer),
        "sentence": sentence,
        "options": options,
        "answer": answer,
        "explanation": "Porque sí.",
    }


def agent(*results: dict[str, object]) -> tuple[MockExamAgent, FakeLLM]:
    llm = FakeLLM(tool_results=list(results))
    return MockExamAgent(llm, language="English", level="B2", rng=random.Random(1)), llm


def test_use_of_language_validates_and_mentions_the_level() -> None:
    good = [gap(f"I have ___ here {n}.", "been", ["be", "been", "being", "was"]) for n in range(5)]
    broken = gap("No gap.", "x", ["x", "y"])
    exam, llm = agent({"exercises": [*good, broken]})

    questions = exam.use_of_language(count=4)

    assert len(questions) == 4 and all(q.answer == "been" for q in questions)
    _, tool, system = llm.tool_calls[0]
    assert tool["name"] == "create_exercises"
    assert "B2" in system and "passive voice" in system


def test_use_of_language_needs_enough_questions() -> None:
    exam, _ = agent({"exercises": [gap("I ___ here.", "am", ["am", "is"])]})

    with pytest.raises(ValueError):
        exam.use_of_language()


def test_reading_keeps_valid_questions() -> None:
    text = "word " * 120
    exam, _ = agent(
        {
            "title": "A trip",
            "text": text,
            "questions": [
                {
                    "question": "Q1?",
                    "options": ["a", "b", "c", "d"],
                    "answer": "b",
                    "explanation": "x",
                },
                {
                    "question": "Q2?",
                    "options": ["a", "b"],
                    "answer": "z",
                    "explanation": "x",
                },  # inválida
                {"question": "Q3?", "options": ["a", "b", "c"], "answer": "C", "explanation": "x"},
            ],
        }
    )

    reading = exam.reading()

    assert reading.title == "A trip"
    assert [q.answer for q in reading.questions] == ["b", "c"]


def test_reading_rejects_a_too_short_text() -> None:
    exam, _ = agent({"title": "x", "text": "too short", "questions": []})

    with pytest.raises(ValueError):
        exam.reading()
