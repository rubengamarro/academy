"""Tests for rubric scoring rules (no Ollama needed)."""

import pytest

from academia.rubric import Criterion, Rubric


def make_rubric(scoring: str, max_score: int, max_words: int = 190) -> Rubric:
    criterion = Criterion("content", "Contenido", "Is it relevant?", ((5, "Great"), (1, "Poor")))
    return Rubric(
        skill_name="exam-demo",
        exam="Demo exam",
        instructions="Mark fairly.",
        min_words=140,
        max_words=max_words,
        min_score=0,
        max_score=max_score,
        scoring=scoring,
        criteria=(criterion,) * 4,
    )


def test_sum_scoring() -> None:
    rubric = make_rubric("sum", max_score=5)

    assert rubric.final_score([3, 4, 3, 2]) == 12
    assert rubric.max_final_score == 20


@pytest.mark.parametrize(
    ("scores", "expected"),
    # 6,25 -> 6,5 · 6,75 -> 7 · 5,75 -> 6 · 5,25 -> 5,5 (como en IELTS)
    [([6, 6, 6, 7], 6.5), ([7, 7, 7, 6], 7.0), ([5, 6, 6, 6], 6.0), ([5, 5, 5, 6], 5.5)],
)
def test_average_scoring_rounds_to_half_band(scores: list[int], expected: float) -> None:
    rubric = make_rubric("average", max_score=9)

    assert rubric.final_score(scores) == expected
    assert rubric.max_final_score == 9


def test_word_limits() -> None:
    rubric = make_rubric("sum", max_score=5)
    no_max = make_rubric("average", max_score=9, max_words=0)

    assert rubric.word_limit == "140-190 words"
    assert not rubric.within_word_limit(120)
    assert rubric.within_word_limit(150)
    assert not rubric.within_word_limit(200)
    assert no_max.word_limit == "at least 140 words"
    assert no_max.within_word_limit(500)


def test_prompt_lists_criteria_and_bands() -> None:
    text = make_rubric("sum", max_score=5).to_prompt()

    assert "Score each criterion from 0 to 5." in text
    assert "## content: Is it relevant?" in text
    assert "- Band 5: Great" in text
