"""Tests for LLMClient.call_tool using a fake Anthropic client (no Ollama needed)."""

from types import SimpleNamespace
from typing import Any

import pytest

from academia.config import Settings
from academia.llm import LLMClient

TOOL: Any = {"name": "report_errors", "input_schema": {"type": "object"}}
TEXT_REPLY = SimpleNamespace(content=[SimpleNamespace(type="text", text="No mistakes!")])
TOOL_REPLY = SimpleNamespace(
    content=[SimpleNamespace(type="tool_use", name="report_errors", input={"errors": []})]
)


class FakeMessages:
    def __init__(self, replies: list[SimpleNamespace]) -> None:
        self.replies = replies
        self.requests: list[dict[str, Any]] = []

    def create(self, **kwargs: Any) -> SimpleNamespace:
        self.requests.append(kwargs)
        return self.replies.pop(0)


def make_llm(replies: list[SimpleNamespace]) -> tuple[LLMClient, FakeMessages]:
    llm = LLMClient(Settings("http://localhost:11434", "ollama", "qwen3:8b"))
    fake = FakeMessages(replies)
    llm._client = SimpleNamespace(messages=fake)  # type: ignore[assignment]
    return llm, fake


def test_call_tool_returns_the_tool_input_and_forces_the_tool() -> None:
    llm, fake = make_llm([TOOL_REPLY])

    assert llm.call_tool([{"role": "user", "content": "hi"}], TOOL) == {"errors": []}
    assert fake.requests[0]["tool_choice"] == {"type": "tool", "name": "report_errors"}


def test_call_tool_retries_when_the_model_answers_with_text() -> None:
    llm, fake = make_llm([TEXT_REPLY, TOOL_REPLY])

    assert llm.call_tool([{"role": "user", "content": "hi"}], TOOL) == {"errors": []}
    assert len(fake.requests) == 2


def test_call_tool_treats_empty_content_as_a_failed_attempt() -> None:
    llm, fake = make_llm([SimpleNamespace(content=None), TOOL_REPLY])

    assert llm.call_tool([{"role": "user", "content": "hi"}], TOOL) == {"errors": []}
    assert len(fake.requests) == 2


def test_call_tool_gives_up_after_all_attempts() -> None:
    llm, _ = make_llm([TEXT_REPLY, TEXT_REPLY])

    with pytest.raises(ValueError):
        llm.call_tool([{"role": "user", "content": "hi"}], TOOL)
