"""Thin wrapper around the official `anthropic` SDK.

Ollama exposes an Anthropic-compatible Messages API, so the same code works
against a local model or the real Claude API. Lo que cambia entre ellos (y
entre modelos de Claude) son unas pocas reglas: si se puede apagar el
razonamiento, si se puede obligar a usar una herramienta... Están todas en
`ModelRules`, así el resto de la app no tiene que saber con quién habla.
"""

import json
from collections.abc import Iterator
from dataclasses import dataclass
from typing import Any

import anthropic
from anthropic.types import Message, MessageParam, ToolParam

from academia.config import Settings, load_settings

# Modelos de Claude que ya no aceptan `tool_choice` forzado (devuelven un error 400).
NO_FORCED_TOOL = (
    "claude-opus-5-5",
    "claude-sonnet-5-5",
    "claude-fable-5-1",
    "claude-fable-5-2",
    "claude-mythos-5-1",
    "claude-mythos-5-2",
)
# Modelos cuyo razonamiento no se puede apagar: solo se reduce con `effort`.
ALWAYS_THINKING = ("claude-opus-5-5", "claude-fable", "claude-mythos")


@dataclass(frozen=True)
class ModelRules:
    """What one model accepts. Cada proveedor (y cada generación de modelos) tiene las suyas."""

    thinking: dict[str, str] | None  # qué enviar en "thinking" (None = no enviarlo)
    effort: str | None = None  # output_config.effort: low = respuestas rápidas y directas
    force_tool: bool = True  # ¿acepta tool_choice que obliga a usar una herramienta?
    tool_temperature: float | None = None  # temperatura baja = JSON más estable (solo Ollama)


def model_rules(provider: str, model: str) -> ModelRules:
    if provider == "ollama":
        # qwen3 "piensa" antes de responder: en CPU eso es muy lento, así que lo apagamos.
        return ModelRules(thinking={"type": "disabled"}, tool_temperature=0.3)
    force_tool = not model.startswith(NO_FORCED_TOOL)
    if model.startswith(ALWAYS_THINKING):
        return ModelRules(thinking=None, effort="low", force_tool=force_tool)
    if model.startswith("claude-sonnet-5-5"):
        # Sonnet 5.5 rechaza "disabled"; "between_tools" es su forma de no razonar.
        return ModelRules(thinking={"type": "between_tools"}, effort="low", force_tool=force_tool)
    if model.startswith("claude-haiku-5"):
        return ModelRules(thinking={"type": "disabled"}, effort="low")
    # Modelos anteriores (Sonnet 5, Opus 5, Haiku 4.5...): sin razonamiento y sin `effort`.
    return ModelRules(thinking={"type": "disabled"}, force_tool=force_tool)


def create_client(settings: Settings) -> anthropic.Anthropic:
    """Build the SDK client for the configured provider."""
    if settings.llm_provider == "claude":
        # Dirección por defecto (la de Anthropic). Sin LLM_API_KEY, el SDK busca
        # ANTHROPIC_API_KEY o la sesión iniciada con `ant auth login`.
        return anthropic.Anthropic(
            api_key=settings.llm_api_key or None, timeout=settings.llm_timeout
        )
    # Ollama: sin reintentos automáticos (repetir 5 minutos de CPU no ayuda).
    return anthropic.Anthropic(
        base_url=settings.llm_base_url,
        api_key=settings.llm_api_key,
        timeout=settings.llm_timeout,
        max_retries=0,
    )


def json_from_text(text: str) -> dict[str, Any] | None:
    """The first JSON object written inside a text, or None (e.g. ```json {...} ```)."""
    start = text.find("{")
    while start != -1:
        try:
            data, _ = json.JSONDecoder().raw_decode(text[start:])
        except json.JSONDecodeError:
            start = text.find("{", start + 1)
            continue
        return data if isinstance(data, dict) else None
    return None


def extract_text(message: Message) -> str:
    """Join the text blocks of a response.

    Una respuesta es una lista de "bloques". qwen3 puede devolver bloques
    `thinking` (su razonamiento interno) además de los `text`; aquí nos
    quedamos solo con el texto final.
    """
    # `or []`: si la respuesta se corta, Ollama puede devolver content=None.
    return "".join(block.text for block in message.content or [] if block.type == "text").strip()


class LLMClient:
    """Talks to the model. The rest of the app only knows these two methods.

    La API de mensajes NO tiene memoria: en cada llamada hay que mandarle
    toda la conversación (`messages`) y las instrucciones (`system`).
    """

    def __init__(self, settings: Settings, max_tokens: int = 1024) -> None:
        self.model = settings.llm_model
        self.provider = settings.llm_provider
        self.rules = model_rules(settings.llm_provider, settings.llm_model)
        # Si el modelo razona, ese razonamiento también gasta tokens de salida.
        self.max_tokens = max_tokens if self.rules.thinking else max(max_tokens, 8000)
        self._client = create_client(settings)

    @property
    def is_local(self) -> bool:
        return self.provider == "ollama"

    def _request_args(self, messages: list[MessageParam], system: str) -> dict[str, Any]:
        args: dict[str, Any] = {
            "model": self.model,
            "max_tokens": self.max_tokens,
            "messages": messages,
        }
        if self.rules.thinking:
            args["thinking"] = self.rules.thinking
        if self.rules.effort:
            args["output_config"] = {"effort": self.rules.effort}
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
        if not self.rules.force_tool:
            # Este modelo no deja obligarle: se lo pedimos en las instrucciones.
            system = f"{system}\n\nAnswer only by calling the {tool['name']} tool.".strip()
        args = self._request_args(messages, system)
        args["tools"] = [tool]
        args["tool_choice"] = (
            {"type": "tool", "name": tool["name"]} if self.rules.force_tool else {"type": "auto"}
        )
        if self.rules.tool_temperature is not None:
            # El SDK ya no tiene `temperature` (la API nueva de Claude la rechaza),
            # pero Ollama sí la entiende: va como campo extra.
            args["extra_body"] = {"temperature": self.rules.tool_temperature}
        for _ in range(attempts):
            message = self._client.messages.create(**args)
            # Si la respuesta se corta (max_tokens), Ollama puede devolver content=None.
            for block in message.content or []:
                if block.type == "tool_use" and block.name == tool["name"]:
                    return dict(block.input)
            # Plan B: a veces el modelo escribe el JSON como texto en vez de usar la herramienta.
            if (data := json_from_text(extract_text(message))) is not None:
                return data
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
