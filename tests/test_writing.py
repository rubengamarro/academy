"""Tests for free-writing correction (sentence splitting and locating mistakes)."""

from fakes import FakeLLM

from academia.agents.analyst import AnalystAgent, LanguageError
from academia.rubric import exam_skill_names, load_tasks
from academia.writing import Sentence, as_session_report, correct_text, locate, split_sentences


def error(original: str, correction: str) -> LanguageError:
    return LanguageError(original, correction, "x", "verb_tense")


def test_split_sentences_keeps_positions() -> None:
    text = "I go home. Then I eat!\nIs it ok?  "

    sentences = split_sentences(text)

    assert [s.text for s in sentences] == ["I go home.", "Then I eat!", "Is it ok?"]
    assert all(text[s.start : s.start + len(s.text)] == s.text for s in sentences)


def test_locate_finds_each_error_in_order() -> None:
    sentence = Sentence("I go and I go again", 10)

    located = locate(sentence, [error("go", "went"), error("go", "went"), error("fly", "flew")], 3)

    assert [(item.start, item.end) for item in located] == [(12, 14), (21, 23), (-1, -1)]
    assert all(item.sentence == 3 for item in located)


def test_correct_text_analyses_every_sentence() -> None:
    go = {
        "original": "go",
        "correction": "went",
        "explanation": "Pasado.",
        "category": "verb_tense",
    }
    feedback = {"summary": "Bien.", "strengths": [], "tips": []}
    llm = FakeLLM(tool_results=[{"errors": [go]}, feedback])
    text = "Yesterday I go home. It was nice."

    correction = correct_text(AnalystAgent(llm), text)

    assert len(correction.sentences) == 2
    assert [(e.start, e.end) for e in correction.errors] == [(12, 14)]
    assert text[12:14] == "go"
    assert correction.feedback is not None and not correction.truncated


def test_free_writing_becomes_a_session_with_errors_per_sentence() -> None:
    go = {
        "message": 2,
        "original": "go",
        "correction": "went",
        "explanation": "",
        "category": "verb_tense",
    }
    llm = FakeLLM(tool_results=[{"errors": [go]}, {}])
    correction = correct_text(AnalystAgent(llm), "Hello there. Yesterday I go.")

    report = as_session_report(correction, "English", "B1")

    assert [len(a.errors) for a in report.analyses] == [0, 1]


def test_every_exam_has_practice_tasks() -> None:
    for skill in exam_skill_names():
        tasks = load_tasks(skill)
        assert len(tasks) >= 2
        assert all(task.prompt and task.title for task in tasks)
