"""Tests for the grammar subagent using a fake model (no Ollama needed)."""

import random

import pytest
from fakes import FakeLLM

from academia.agents.analyst import LanguageError
from academia.agents.grammar import Exercise, GrammarAgent


def item(sentence: str, options: list[str], answer: str) -> dict[str, object]:
    return {"sentence": sentence, "options": options, "answer": answer, "explanation": "Porque sí."}


def make_agent(*results: dict[str, object]) -> tuple[GrammarAgent, FakeLLM]:
    llm = FakeLLM(tool_results=list(results))
    return GrammarAgent(llm, rng=random.Random(0)), llm


def test_create_exercises_uses_the_category_and_student_errors() -> None:
    agent, llm = make_agent({"exercises": [item("I ___ home.", ["went", "go", "goes"], "went")]})
    mistakes = [LanguageError("go", "went", "Pasado.", "verb_tense")]

    exercises = agent.create_exercises("verb_tense", count=1, student_errors=mistakes)

    messages, tool, system = llm.tool_calls[0]
    assert tool["name"] == "create_exercises"
    assert "verb_tense" in system and "Yesterday I go" in system  # ejemplo de la taxonomía
    assert "go -> went" in str(messages[0]["content"])
    assert exercises[0].answer == "went"
    assert sorted(exercises[0].options) == ["go", "goes", "went"]


def test_invalid_exercises_are_dropped() -> None:
    agent, _ = make_agent(
        {
            "exercises": [
                item("No gap here.", ["a", "b"], "a"),
                item("Two ___ gaps ___.", ["a", "b"], "a"),
                item("I ___ home.", ["went", "go"], "gone"),  # la respuesta no es una opción
                item("I ___ home.", ["went"], "went"),  # una sola opción
                item("She ____ tired.", ["is", "are", "am"], "IS"),  # válido tras normalizar
            ]
        }
    )

    exercises = agent.create_exercises("verb_tense", count=5)

    assert len(exercises) == 1
    assert exercises[0].sentence == "She ___ tired."
    assert exercises[0].answer == "is"


def test_full_sentence_must_match_the_filled_gap() -> None:
    good = {**item("I ___ home.", ["went", "go"], "went"), "full_sentence": "I went home."}
    broken = {**item("Last week ___ home.", ["saw", "see"], "saw"), "full_sentence": "I went."}
    agent, _ = make_agent({"exercises": [broken, good]})

    exercises = agent.create_exercises("verb_tense", count=5)

    assert [e.sentence for e in exercises] == ["I ___ home."]


def test_asks_for_spare_exercises() -> None:
    agent, llm = make_agent({"exercises": [item("I ___ home.", ["went", "go"], "went")]})

    agent.create_exercises("verb_tense", count=5)

    messages, _, _ = llm.tool_calls[0]
    assert "Create 7 exercises." in str(messages[0]["content"])


def test_no_valid_exercise_raises() -> None:
    agent, _ = make_agent({"exercises": []})

    with pytest.raises(ValueError):
        agent.create_exercises("article")


def test_unknown_category_raises() -> None:
    agent, _ = make_agent()

    with pytest.raises(ValueError):
        agent.create_exercises("made_up")


def test_only_the_requested_number_is_returned() -> None:
    many = [item(f"I ___ {n}.", ["a", "b"], "a") for n in range(6)]
    agent, _ = make_agent({"exercises": many})

    assert len(agent.create_exercises("verb_tense", count=3)) == 3


@pytest.mark.parametrize(
    ("given", "expected"),
    [("a", "went"), ("B)", "go"), ("3", "goes"), ("  GOES ", "goes"), ("z", None), ("9", None)],
)
def test_resolve_accepts_letter_number_or_text(given: str, expected: str | None) -> None:
    exercise = Exercise("I ___ home.", ("went", "go", "goes"), "went", "")

    assert exercise.resolve(given) == expected


def test_resolve_prefers_the_option_text_over_a_letter() -> None:
    # Ejercicio de artículos: escribir "a" es la palabra "a", no la primera opción.
    exercise = Exercise("___ egg.", ("an", "a", "the"), "an", "")

    assert exercise.resolve("a") == "a"
    assert exercise.resolve("1") == "an"


def test_is_correct() -> None:
    exercise = Exercise("I ___ home.", ("went", "go"), "went", "")

    assert exercise.is_correct("went")
    assert not exercise.is_correct("go")
