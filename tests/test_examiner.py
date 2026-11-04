"""Tests for the examiner subagent using the real B2 rubric skill and a fake model."""

import pytest
from fakes import FakeLLM

from academia.agents.examiner import ExaminerAgent, count_words

B2 = "exam-b2-first-writing"
B2_CRITERIA = ["content", "communicative_achievement", "organisation", "language"]


def marks(*scores: object) -> dict[str, object]:
    result: dict[str, object] = {
        code: {"comment": f"Comentario {code}.", "score": score}
        for code, score in zip(B2_CRITERIA, scores, strict=True)
    }
    result["summary"] = "Buen texto."
    result["improvements"] = ["Usa más conectores.", ""]
    return result


def test_evaluate_builds_the_tool_from_the_rubric() -> None:
    llm = FakeLLM(tool_results=[marks(3, 4, 3, 2)])

    ExaminerAgent(llm).evaluate(B2, "My essay text.", task="Write an essay about phones.")

    messages, tool, system = llm.tool_calls[0]
    properties = tool["input_schema"]["properties"]
    assert tool["name"] == "submit_evaluation"
    assert set(B2_CRITERIA) <= set(properties)
    assert properties["content"]["properties"]["score"]["maximum"] == 5
    assert "B2 First" in system and "Band 5" in system
    assert "Write an essay about phones." in str(messages[0]["content"])


def test_evaluate_computes_the_final_score_in_code() -> None:
    llm = FakeLLM(tool_results=[marks(3, 4, 3, 2)])
    text = "word " * 150

    evaluation = ExaminerAgent(llm).evaluate(B2, text)

    assert [c.score for c in evaluation.criteria] == [3, 4, 3, 2]
    assert evaluation.final_score == 12
    assert evaluation.max_final_score == 20
    assert evaluation.word_count == 150 and evaluation.within_word_limit
    assert evaluation.improvements == ("Usa más conectores.",)


def test_scores_are_clamped_and_coerced() -> None:
    llm = FakeLLM(tool_results=[marks(9, -1, "4", 2.6)])

    evaluation = ExaminerAgent(llm).evaluate(B2, "short text")

    assert [c.score for c in evaluation.criteria] == [5, 0, 4, 3]
    assert not evaluation.within_word_limit


def test_missing_criterion_raises() -> None:
    result = marks(3, 3, 3, 3)
    del result["language"]
    llm = FakeLLM(tool_results=[result])

    with pytest.raises(ValueError):
        ExaminerAgent(llm).evaluate(B2, "text")


def test_count_words() -> None:
    assert count_words("  Hello   world,\nthis is   a test. ") == 6
