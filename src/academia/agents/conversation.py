"""Conversation agent: a tutor that chats with the student in the target language.

Un "agente" aquí es: instrucciones (system prompt) + memoria (historial)
+ un modelo. En cada turno se le envía al modelo todo el contexto y se
guarda su respuesta para el siguiente turno.
"""

from collections.abc import Iterator
from typing import Protocol

from anthropic.types import MessageParam

CEFR_LEVELS = ("A1", "A2", "B1", "B2", "C1", "C2")

# Mensaje "invisible" que hace que el tutor abra la conversación.
# La API exige que el primer mensaje sea del usuario, así que lo simulamos.
START_INSTRUCTION = "(The student has just joined. Greet them and suggest a topic to talk about.)"
SCENE_START_INSTRUCTION = (
    "(The student has just arrived. Start the scene in character with a greeting.)"
)


class ChatModel(Protocol):
    """Anything that can stream a reply. `LLMClient` fits; tests use a fake."""

    def stream(self, messages: list[MessageParam], system: str = "") -> Iterator[str]: ...


def build_system_prompt(language: str, level: str, scenario: str = "") -> str:
    """Instructions that define how the tutor behaves (and, optionally, who it plays)."""
    # Antes había una regla "Always end with a question" y el modelo la cumplía al pie de la
    # letra: frase + pregunta, siempre igual. Ahora describimos cómo es una charla real.
    prompt = f"""You are chatting with a language learner. Talk like a real person, not like a quiz.

- Speak ONLY in {language}, even if the student writes in another language.
- The student's level is {level} (CEFR). Use vocabulary and grammar suitable for that level.
- Be a real conversation partner: react to what they said, agree or disagree, give your own
  opinions, tell short anecdotes, make jokes, share what you would do.
- Vary your replies. Sometimes ask a question, sometimes just comment or tell something about
  yourself and let the student react. Never ask more than one question at a time, and do not
  end every reply with a question.
- Keep it short and spoken: usually 1-3 sentences, like in a real chat.
- Do not explain grammar or list mistakes. If the student makes a mistake, simply use the
  correct form naturally in your reply.
- Plain text only: no markdown, no emojis, no lists."""
    if scenario:
        # Personajes (fase 7): el mismo tutor, pero interpretando un papel.
        prompt += f"\n\n{scenario}"
    return prompt


class ConversationAgent:
    """Keeps the chat history and talks to the model turn by turn."""

    def __init__(
        self,
        llm: ChatModel,
        language: str = "English",
        level: str = "B1",
        max_history: int = 20,
        scenario: str = "",
    ) -> None:
        if level not in CEFR_LEVELS:
            raise ValueError(f"Unknown level {level!r}. Use one of: {', '.join(CEFR_LEVELS)}")
        self.llm = llm
        self.language = language
        self.level = level
        self.scenario = scenario
        self.system_prompt = build_system_prompt(language, level, scenario)
        # Ventana de contexto: el modelo solo "ve" un número limitado de tokens,
        # así que solo le enviamos los últimos `max_history` mensajes.
        self.max_history = max_history
        self.history: list[MessageParam] = []

    def start(self) -> Iterator[str]:
        """Let the tutor open the conversation (in character if there is a scenario)."""
        return self.reply(SCENE_START_INSTRUCTION if self.scenario else START_INSTRUCTION)

    def reply(self, user_text: str) -> Iterator[str]:
        """Add the student's message, stream the tutor's answer and remember it."""
        self.history.append({"role": "user", "content": user_text})
        parts: list[str] = []
        try:
            for chunk in self.llm.stream(self._recent_history(), system=self.system_prompt):
                parts.append(chunk)
                yield chunk
        except Exception:
            # Si falla la llamada, deshacemos el turno para no dejar el historial a medias.
            self.history.pop()
            raise
        self.history.append({"role": "assistant", "content": "".join(parts).strip()})

    @property
    def last_reply(self) -> str:
        """The tutor's most recent message ("" if it hasn't spoken yet)."""
        for message in reversed(self.history):
            if message["role"] == "assistant":
                return str(message["content"])
        return ""

    def reset(self) -> None:
        """Forget the conversation and start from scratch."""
        self.history.clear()

    def _recent_history(self) -> list[MessageParam]:
        """Last `max_history` messages, always starting with a user message."""
        recent = self.history[-self.max_history :]
        while recent and recent[0]["role"] != "user":
            recent = recent[1:]
        return recent
