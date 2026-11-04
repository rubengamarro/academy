"""Orchestrator: the head tutor that talks to the student and decides what to do.

Bucle de agente: en cada paso le enviamos al modelo la conversación y las
herramientas disponibles. Si responde con texto, hemos terminado. Si pide
usar una herramienta (stop_reason "tool_use"), el código la ejecuta, le
devuelve el resultado ("tool_result") y vuelve a preguntarle. Así el modelo
encadena pasos: mirar el progreso -> elegir una actividad -> comentar el
resultado... Quien decide qué hacer y en qué orden es el modelo, no el código.
"""

import json
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any, Protocol

from anthropic.types import MessageParam, ToolParam

MAX_STEPS = 6  # límite de seguridad para que el bucle no sea infinito
STEP_LIMIT_REPLY = "Lo siento, me he liado. ¿Puedes repetirme qué quieres hacer?"
EMPTY_REPLY = "Perdona, no sé qué responder. ¿Puedes decírmelo de otra forma?"


@dataclass(frozen=True)
class Tool:
    """Something the orchestrator can do: a description for the model plus real code."""

    name: str
    description: str
    input_schema: dict[str, Any]
    handler: Callable[[dict[str, Any]], Any]  # recibe los argumentos, devuelve algo serializable

    def to_param(self) -> ToolParam:
        """What the model sees: name, description and argument schema (not the code)."""
        return {
            "name": self.name,
            "description": self.description,
            "input_schema": self.input_schema,
        }


class AgentModel(Protocol):
    """Anything that answers with a full message. `LLMClient` fits; tests use a fake."""

    def create(
        self, messages: list[MessageParam], system: str = "", tools: list[ToolParam] | None = None
    ) -> Any: ...


# Se llama antes de ejecutar cada herramienta (para enseñar en pantalla qué hace el agente).
ToolCallback = Callable[[str, dict[str, Any]], None]


def build_system_prompt(language: str, level: str, native_language: str) -> str:
    return f"""You are the head tutor of a language academy. The student is learning {language}
(level {level}) and their native language is {native_language}.

- Always talk to the student in {native_language}. Be friendly and brief: 1-3 sentences.
- Plain text only: no markdown (no **bold**, no lists), because it is shown in a terminal.
- You have tools to look at the student's data and to start activities. Use them instead
  of guessing: never invent statistics or results.
- When the student asks what to practise, look at their progress first and recommend
  something concrete based on it.
- Activities (conversation, grammar, writing) are run by specialist tutors through your
  tools. If the student clearly asks for one, start it straight away. If you are only
  recommending one, start it when the student agrees.
- To grade a writing you need the path of a text file: ask for it if you don't have it.
- When an activity tool returns, the activity is over: comment on the result in simple
  words and suggest a next step."""


class Orchestrator:
    """Talks to the student and uses tools in a loop until it has an answer."""

    def __init__(
        self,
        llm: AgentModel,
        tools: list[Tool],
        language: str = "English",
        level: str = "B1",
        native_language: str = "Spanish",
        max_steps: int = MAX_STEPS,
        on_tool_call: ToolCallback | None = None,
        system_prompt: str | None = None,
    ) -> None:
        self.llm = llm
        self.tools = {tool.name: tool for tool in tools}
        # La web usa sus propias instrucciones (Félix y botones); la terminal, las de aquí.
        self.system_prompt = system_prompt or build_system_prompt(language, level, native_language)
        self.max_steps = max_steps
        self.on_tool_call = on_tool_call
        # Toda la conversación, incluidas las llamadas a herramientas y sus resultados:
        # así el orquestador recuerda lo que ya ha hecho en esta sesión.
        self.history: list[MessageParam] = []

    def reply(self, user_text: str) -> str:
        """Run the agent loop for one student message and return the final answer."""
        self.history.append({"role": "user", "content": user_text})
        tool_params = [tool.to_param() for tool in self.tools.values()]

        for _ in range(self.max_steps):
            message = self.llm.create(self.history, system=self.system_prompt, tools=tool_params)
            blocks = list(message.content or [])
            tool_uses = [block for block in blocks if block.type == "tool_use"]

            if not tool_uses:
                # Sin herramientas que ejecutar: esta es la respuesta para el alumno.
                text = _text_of(blocks) or EMPTY_REPLY
                self.history.append({"role": "assistant", "content": text})
                return text

            # El modelo pidió herramientas: guardamos su petición, las ejecutamos
            # y le devolvemos los resultados en un mensaje "user" con tool_result.
            self.history.append({"role": "assistant", "content": _to_params(blocks)})
            results = [self._run_tool(block) for block in tool_uses]
            self.history.append({"role": "user", "content": results})

        # Demasiados pasos: cerramos el turno con un mensaje para no dejar el historial a medias.
        self.history.append({"role": "assistant", "content": STEP_LIMIT_REPLY})
        return STEP_LIMIT_REPLY

    def _run_tool(self, block: Any) -> dict[str, Any]:
        """Execute one tool call and wrap the outcome as a tool_result block."""
        arguments = dict(block.input or {})
        if self.on_tool_call:
            self.on_tool_call(block.name, arguments)
        tool = self.tools.get(block.name)
        if tool is None:
            return _tool_result(block.id, f"Unknown tool {block.name!r}.", is_error=True)
        try:
            output = tool.handler(arguments)
        except Exception as error:  # noqa: BLE001
            # Un fallo de la herramienta no rompe el programa: se lo contamos al modelo
            # (is_error) para que decida qué hacer, igual que haría una persona.
            return _tool_result(block.id, f"{type(error).__name__}: {error}", is_error=True)
        return _tool_result(block.id, output)


def _tool_result(tool_use_id: str, output: Any, is_error: bool = False) -> dict[str, Any]:
    content = output if isinstance(output, str) else json.dumps(output, ensure_ascii=False)
    result: dict[str, Any] = {"type": "tool_result", "tool_use_id": tool_use_id, "content": content}
    if is_error:
        result["is_error"] = True
    return result


def _to_params(blocks: list[Any]) -> list[dict[str, Any]]:
    """Turn the response blocks into plain dicts we can send back in the next call."""
    params: list[dict[str, Any]] = []
    for block in blocks:
        if block.type == "text" and block.text.strip():
            params.append({"type": "text", "text": block.text})
        elif block.type == "tool_use":
            params.append(
                {"type": "tool_use", "id": block.id, "name": block.name, "input": block.input}
            )
    return params


def _text_of(blocks: list[Any]) -> str:
    return "".join(block.text for block in blocks if block.type == "text").strip()
