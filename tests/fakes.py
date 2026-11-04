"""Fake models shared by the tests: they behave like `LLMClient` without calling Ollama."""

from collections.abc import Iterator
from typing import Any

from anthropic.types import MessageParam, ToolParam


class FakeLLM:
    """Streams fixed chunks for the tutor and returns queued tool inputs for the analyst."""

    def __init__(
        self,
        chunks: list[str] | None = None,
        tool_results: list[dict[str, Any] | Exception] | None = None,
        fail: bool = False,
    ) -> None:
        self.chunks = chunks or ["Hello", " there!"]
        self.tool_results = list(tool_results or [])
        self.fail = fail
        self.calls: list[tuple[list[MessageParam], str]] = []
        self.tool_calls: list[tuple[list[MessageParam], ToolParam, str]] = []

    def stream(self, messages: list[MessageParam], system: str = "") -> Iterator[str]:
        self.calls.append((list(messages), system))
        if self.fail:
            raise RuntimeError("model unavailable")
        yield from self.chunks

    def call_tool(
        self, messages: list[MessageParam], tool: ToolParam, system: str = ""
    ) -> dict[str, Any]:
        self.tool_calls.append((list(messages), tool, system))
        result = self.tool_results.pop(0) if self.tool_results else {}
        if isinstance(result, Exception):
            raise result
        return result
