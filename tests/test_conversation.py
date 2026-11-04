"""Tests for the conversation agent using a fake model (no Ollama needed)."""

from collections.abc import Iterator

import pytest
from anthropic.types import MessageParam

from academia.agents.conversation import START_INSTRUCTION, ConversationAgent


class FakeLLM:
    """Pretends to be the model: records what it receives and replies with fixed chunks."""

    def __init__(self, chunks: list[str] | None = None, fail: bool = False) -> None:
        self.chunks = chunks or ["Hello", " there!"]
        self.fail = fail
        self.calls: list[tuple[list[MessageParam], str]] = []

    def stream(self, messages: list[MessageParam], system: str = "") -> Iterator[str]:
        self.calls.append((list(messages), system))
        if self.fail:
            raise RuntimeError("model unavailable")
        yield from self.chunks


def test_reply_streams_chunks_and_saves_both_turns() -> None:
    agent = ConversationAgent(FakeLLM())

    chunks = list(agent.reply("Hi!"))

    assert chunks == ["Hello", " there!"]
    assert agent.history == [
        {"role": "user", "content": "Hi!"},
        {"role": "assistant", "content": "Hello there!"},
    ]


def test_system_prompt_uses_language_and_level() -> None:
    llm = FakeLLM()
    agent = ConversationAgent(llm, language="French", level="A2")

    list(agent.reply("Bonjour"))

    _, system = llm.calls[0]
    assert "French" in system
    assert "A2" in system


def test_previous_turns_are_sent_to_the_model() -> None:
    llm = FakeLLM()
    agent = ConversationAgent(llm)

    list(agent.reply("first"))
    list(agent.reply("second"))

    messages, _ = llm.calls[1]
    assert [m["content"] for m in messages] == ["first", "Hello there!", "second"]


def test_start_sends_hidden_instruction() -> None:
    llm = FakeLLM()
    agent = ConversationAgent(llm)

    list(agent.start())

    messages, _ = llm.calls[0]
    assert messages == [{"role": "user", "content": START_INSTRUCTION}]


def test_reset_clears_history() -> None:
    agent = ConversationAgent(FakeLLM())
    list(agent.reply("Hi!"))

    agent.reset()

    assert agent.history == []


def test_only_recent_history_is_sent_and_starts_with_user() -> None:
    llm = FakeLLM()
    agent = ConversationAgent(llm, max_history=4)

    for text in ["one", "two", "three"]:
        list(agent.reply(text))

    messages, _ = llm.calls[-1]
    # Los 4 últimos son [assistant, "two", assistant, "three"]: se descarta el
    # primer assistant porque la conversación debe empezar con el usuario.
    assert [m["content"] for m in messages] == ["two", "Hello there!", "three"]


def test_failed_call_does_not_leave_half_a_turn() -> None:
    agent = ConversationAgent(FakeLLM(fail=True))

    with pytest.raises(RuntimeError):
        list(agent.reply("Hi!"))

    assert agent.history == []


def test_unknown_level_is_rejected() -> None:
    with pytest.raises(ValueError):
        ConversationAgent(FakeLLM(), level="Z9")
