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


def make_claude(model: str, replies: list[SimpleNamespace]) -> tuple[LLMClient, FakeMessages]:
    llm = LLMClient(Settings("", "sk-test", model, llm_provider="claude"))
    fake = FakeMessages(replies)
    llm._client = SimpleNamespace(messages=fake)  # type: ignore[assignment]
    return llm, fake


def test_ollama_turns_thinking_off_and_uses_a_low_temperature_for_tools() -> None:
    llm, fake = make_llm([TOOL_REPLY])

    llm.call_tool([{"role": "user", "content": "hi"}], TOOL)

    request = fake.requests[0]
    assert request["thinking"] == {"type": "disabled"}
    assert request["extra_body"] == {"temperature": 0.3}
    assert "output_config" not in request and llm.is_local


def test_json_written_as_text_is_used_instead_of_retrying() -> None:
    reply = SimpleNamespace(
        content=[SimpleNamespace(type="text", text='Sure! ```json\n{"errors": []}\n```')]
    )
    llm, fake = make_llm([reply])

    assert llm.call_tool([{"role": "user", "content": "hi"}], TOOL) == {"errors": []}
    assert len(fake.requests) == 1


def test_claude_haiku_can_force_the_tool_without_thinking() -> None:
    llm, fake = make_claude("claude-haiku-5-5", [TOOL_REPLY])

    llm.call_tool([{"role": "user", "content": "hi"}], TOOL, system="Be kind.")

    request = fake.requests[0]
    assert request["tool_choice"] == {"type": "tool", "name": "report_errors"}
    assert request["thinking"] == {"type": "disabled"}
    assert request["output_config"] == {"effort": "low"}
    assert "extra_body" not in request and not llm.is_local


def test_newer_claude_models_get_the_tool_requested_in_the_prompt() -> None:
    llm, fake = make_claude("claude-opus-5-5", [TOOL_REPLY])

    llm.call_tool([{"role": "user", "content": "hi"}], TOOL, system="Be kind.")

    request = fake.requests[0]
    assert request["tool_choice"] == {"type": "auto"}
    assert "thinking" not in request  # en Opus 5.5 no se puede apagar
    assert "calling the report_errors tool" in request["system"]
    assert request["max_tokens"] >= 8000  # el razonamiento también gasta tokens


def test_sonnet_5_5_uses_between_tools_to_skip_thinking() -> None:
    llm, fake = make_claude("claude-sonnet-5-5", [TOOL_REPLY])

    llm.call_tool([{"role": "user", "content": "hi"}], TOOL)

    assert fake.requests[0]["thinking"] == {"type": "between_tools"}
    assert fake.requests[0]["tool_choice"] == {"type": "auto"}
