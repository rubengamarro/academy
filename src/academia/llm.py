"""Thin wrapper around the official `anthropic` SDK.

Ollama exposes an Anthropic-compatible Messages API, so the same code works
against a local model or the real Claude API: only the settings change.
"""

from collections.abc import Iterator
from typing import Any

import anthropic
from anthropic.types import Message, MessageParam, ToolParam

from academia.config import Settings, load_settings


def create_client(settings: Settings) -> anthropic.Anthropic:
    """Build an Anthropic client pointing at the configured base URL."""
    return anthropic.Anthropic(base_url=settings.llm_base_url, api_key=settings.llm_api_key)


def extract_text(message: Message) -> str:
    """Join the text blocks of a response.

    Una respuesta es una lista de "bloques". qwen3 puede devolver bloques
    `thinking` (su razonamiento interno) además de los `text`; aquí nos
    quedamos solo con el texto final.
    """
    return "".join(block.text for block in message.content if block.type == "text").strip()


class LLMClient:
    """Talks to the model. The rest of the app only knows these two methods.

    La API de mensajes NO tiene memoria: en cada llamada hay que mandarle
    toda la conversación (`messages`) y las instrucciones (`system`).
    """

    def __init__(self, settings: Settings, max_tokens: int = 1024) -> None:
        self.model = settings.llm_model
        self.max_tokens = max_tokens
        self._client = create_client(settings)

    def _request_args(self, messages: list[MessageParam], system: str) -> dict[str, Any]:
        args: dict[str, Any] = {
            "model": self.model,
            "max_tokens": self.max_tokens,
            "messages": messages,
            # qwen3 "piensa" antes de responder: en CPU eso es muy lento y para
            # conversar no hace falta, así que lo apagamos.
            "thinking": {"type": "disabled"},
        }
        if system:
            args["system"] = system
        return args

    def complete(self, messages: list[MessageParam], system: str = "") -> str:
        """Send the conversation and return the whole reply at once."""
        message = self._client.messages.create(**self._request_args(messages, system))
        return extract_text(message)

    def stream(self, messages: list[MessageParam], system: str = "") -> Iterator[str]:
        """Send the conversation and yield the reply in small text chunks.

        Streaming: el modelo genera palabra a palabra; así las mostramos según
        llegan en vez de esperar a que termine la respuesta entera.
        """
        with self._client.messages.stream(**self._request_args(messages, system)) as stream:
            yield from stream.text_stream

    def call_tool(
        self, messages: list[MessageParam], tool: ToolParam, system: str = "", attempts: int = 2
    ) -> dict[str, Any]:
        """Force the model to answer by "calling" `tool` and return the tool's input.

        Tool use: le describimos al modelo una herramienta con un esquema JSON y
        él responde con los argumentos con los que la llamaría. Aquí la usamos
        para obtener datos estructurados (un "formulario" relleno) en vez de
        texto libre. `tool_choice` le obliga a usar esa herramienta... aunque un
        modelo local a veces contesta con texto igualmente, por eso reintentamos.
        """
        args = self._request_args(messages, system)
        args["tools"] = [tool]
        args["tool_choice"] = {"type": "tool", "name": tool["name"]}
        for _ in range(attempts):
            message = self._client.messages.create(**args)
            # Si la respuesta se corta (max_tokens), Ollama puede devolver content=None.
            for block in message.content or []:
                if block.type == "tool_use" and block.name == tool["name"]:
                    return dict(block.input)
        raise ValueError(f"The model did not call the {tool['name']!r} tool.")

    def create(
        self, messages: list[MessageParam], system: str = "", tools: list[ToolParam] | None = None
    ) -> Message:
        """One raw call with tools the model MAY use (it decides). Returns the whole message.

        A diferencia de `call_tool`, aquí no forzamos ninguna herramienta: el
        modelo elige si contesta con texto o pide usar una (stop_reason="tool_use").
        Es la pieza básica del bucle de agente.
        """
        args = self._request_args(messages, system)
        if tools:
            args["tools"] = tools
        return self._client.messages.create(**args)


def ask(prompt: str, settings: Settings | None = None, max_tokens: int = 1024) -> str:
    """Send a single user message to the model and return its text reply."""
    llm = LLMClient(settings or load_settings(), max_tokens=max_tokens)
    return llm.complete([{"role": "user", "content": prompt}])
