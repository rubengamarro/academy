"""Tests for the tutoring session (tutor + analyst) using a fake model."""

from fakes import FakeLLM

from academia.agents.analyst import AnalystAgent
from academia.agents.conversation import ConversationAgent
from academia.session import TutoringSession

FEEDBACK = {"summary": "Bien.", "strengths": ["Vocabulario"], "tips": ["Pasado simple"]}


def make_session(llm: FakeLLM) -> TutoringSession:
    return TutoringSession(ConversationAgent(llm), AnalystAgent(llm))


def test_send_records_turn_with_tutor_context() -> None:
    session = make_session(FakeLLM())
    list(session.start())

    list(session.send("Hi!"))

    assert len(session.turns) == 1
    assert session.turns[0].student_text == "Hi!"
    assert session.turns[0].tutor_context == "Hello there!"


def test_turns_survive_a_conversation_restart() -> None:
    session = make_session(FakeLLM())
    list(session.send("first"))

    list(session.restart_conversation())
    list(session.send("second"))

    assert [t.student_text for t in session.turns] == ["first", "second"]


def test_finish_analyzes_all_messages_in_one_batch_and_adds_feedback() -> None:
    go_error = {
        "message": 1,
        "original": "go",
        "correction": "went",
        "explanation": "x",
        "category": "grammar",
    }
    llm = FakeLLM(tool_results=[{"errors": [go_error]}, FEEDBACK])
    session = make_session(llm)
    list(session.send("I go"))
    list(session.send("Fine"))
    progress: list[tuple[int, int]] = []

    report = session.finish(on_progress=lambda n, total: progress.append((n, total)))

    assert progress == [(0, 2), (2, 2)]
    assert report.category_labels["verb_tense"] == "Tiempo verbal"  # de la skill
    assert [len(a.errors) for a in report.analyses] == [1, 0]
    assert report.feedback is not None and report.feedback.summary == "Bien."
    # 1 lote con los 2 mensajes + 1 feedback = 2 llamadas (antes eran 3)
    assert [tool["name"] for _, tool, _ in llm.tool_calls] == ["report_errors", "give_feedback"]


def test_a_failed_batch_is_marked_and_the_rest_continue() -> None:
    llm = FakeLLM(tool_results=[ValueError("no tool call"), {"errors": []}, FEEDBACK])
    session = TutoringSession(ConversationAgent(llm), AnalystAgent(llm, batch_size=1))
    list(session.send("one"))
    list(session.send("two"))

    report = session.finish()

    assert [a.failed for a in report.analyses] == [True, False]


def test_failed_feedback_still_gives_a_report() -> None:
    llm = FakeLLM(tool_results=[{"errors": []}, ValueError("no tool call")])
    session = make_session(llm)
    list(session.send("one"))

    report = session.finish()

    assert report.feedback is None
    assert report.total_messages == 1


def test_empty_session_skips_the_analyst() -> None:
    llm = FakeLLM()
    session = make_session(llm)

    report = session.finish()

    assert report.total_messages == 0
    assert report.feedback is None
    assert llm.tool_calls == []
