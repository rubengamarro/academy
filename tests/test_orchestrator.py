"""Tests for the orchestrator's agent loop, using a scripted fake model."""

import json
from types import SimpleNamespace
from typing import Any

from academia.agents.orchestrator import EMPTY_REPLY, STEP_LIMIT_REPLY, Orchestrator, Tool


def text(value: str) -> SimpleNamespace:
    return SimpleNamespace(type="text", text=value)


def tool_use(name: str, tool_id: str = "call_1", **arguments: Any) -> SimpleNamespace:
    return SimpleNamespace(type="tool_use", id=tool_id, name=name, input=arguments)


def reply(*blocks: SimpleNamespace) -> SimpleNamespace:
    return SimpleNamespace(content=list(blocks))


class ScriptedLLM:
    """Returns the given replies in order and records every request."""

    def __init__(self, *replies: SimpleNamespace) -> None:
        self.replies = list(replies)
        self.requests: list[dict[str, Any]] = []

    def create(self, messages: Any, system: str = "", tools: Any = None) -> SimpleNamespace:
        # Copiamos los mensajes: el orquestador sigue modificando su historial después.
        self.requests.append({"messages": json.loads(json.dumps(messages)), "tools": tools})
        return self.replies.pop(0)


def echo_tool(calls: list[dict[str, Any]]) -> Tool:
    def handler(arguments: dict[str, Any]) -> dict[str, Any]:
        calls.append(arguments)
        return {"echo": arguments}

    schema = {"type": "object", "properties": {"word": {"type": "string"}}}
    return Tool("echo", "Repeat a word.", schema, handler)


def test_plain_answer_needs_no_tools() -> None:
    llm = ScriptedLLM(reply(text("¡Hola!")))
    orchestrator = Orchestrator(llm, tools=[])

    assert orchestrator.reply("Hola") == "¡Hola!"
    assert orchestrator.history == [
        {"role": "user", "content": "Hola"},
        {"role": "assistant", "content": "¡Hola!"},
    ]


def test_tool_call_is_executed_and_its_result_sent_back() -> None:
    calls: list[dict[str, Any]] = []
    seen: list[str] = []
    llm = ScriptedLLM(
        reply(text("Voy a mirarlo."), tool_use("echo", "call_7", word="hi")),
        reply(text("La herramienta dijo hi.")),
    )
    orchestrator = Orchestrator(
        llm, tools=[echo_tool(calls)], on_tool_call=lambda name, args: seen.append(name)
    )

    answer = orchestrator.reply("Usa la herramienta")

    assert answer == "La herramienta dijo hi."
    assert calls == [{"word": "hi"}]
    assert seen == ["echo"]
    # 2.ª llamada al modelo: lleva la petición de herramienta y su resultado.
    second = llm.requests[1]["messages"]
    assert second[1]["content"][1] == {
        "type": "tool_use",
        "id": "call_7",
        "name": "echo",
        "input": {"word": "hi"},
    }
    result = second[2]["content"][0]
    assert result["type"] == "tool_result" and result["tool_use_id"] == "call_7"
    assert json.loads(result["content"]) == {"echo": {"word": "hi"}}


def test_tools_are_offered_without_their_code() -> None:
    llm = ScriptedLLM(reply(text("ok")))
    Orchestrator(llm, tools=[echo_tool([])]).reply("hola")

    assert llm.requests[0]["tools"] == [
        {
            "name": "echo",
            "description": "Repeat a word.",
            "input_schema": {"type": "object", "properties": {"word": {"type": "string"}}},
        }
    ]


def test_unknown_tool_is_reported_as_error() -> None:
    llm = ScriptedLLM(reply(tool_use("made_up")), reply(text("Perdona.")))
    orchestrator = Orchestrator(llm, tools=[])

    assert orchestrator.reply("hola") == "Perdona."
    result = llm.requests[1]["messages"][2]["content"][0]
    assert result["is_error"] is True
    assert "made_up" in result["content"]


def test_failing_tool_is_reported_to_the_model_not_raised() -> None:
    def broken(arguments: dict[str, Any]) -> None:
        raise RuntimeError("database locked")

    tool = Tool("broken", "Always fails.", {"type": "object", "properties": {}}, broken)
    llm = ScriptedLLM(reply(tool_use("broken")), reply(text("No he podido.")))

    assert Orchestrator(llm, tools=[tool]).reply("hola") == "No he podido."
    result = llm.requests[1]["messages"][2]["content"][0]
    assert result["is_error"] is True
    assert result["content"] == "RuntimeError: database locked"


def test_step_limit_stops_the_loop_and_closes_the_turn() -> None:
    llm = ScriptedLLM(*[reply(tool_use("echo", f"call_{n}")) for n in range(3)])
    orchestrator = Orchestrator(llm, tools=[echo_tool([])], max_steps=3)

    assert orchestrator.reply("hola") == STEP_LIMIT_REPLY
    assert len(llm.requests) == 3
    assert orchestrator.history[-1] == {"role": "assistant", "content": STEP_LIMIT_REPLY}


def test_empty_answer_gets_a_fallback() -> None:
    llm = ScriptedLLM(SimpleNamespace(content=None))

    assert Orchestrator(llm, tools=[]).reply("hola") == EMPTY_REPLY


def test_history_is_kept_between_turns() -> None:
    llm = ScriptedLLM(reply(text("Primera.")), reply(text("Segunda.")))
    orchestrator = Orchestrator(llm, tools=[])

    orchestrator.reply("uno")
    orchestrator.reply("dos")

    assert [m["content"] for m in llm.requests[1]["messages"]] == ["uno", "Primera.", "dos"]


def test_system_prompt_mentions_languages_and_level() -> None:
    orchestrator = Orchestrator(
        ScriptedLLM(), tools=[], language="French", level="A2", native_language="Spanish"
    )

    assert "French" in orchestrator.system_prompt
    assert "A2" in orchestrator.system_prompt
    assert "Spanish" in orchestrator.system_prompt
