"""A tutoring session: coordinates the tutor and the analyst subagent.

De momento es código normal (no un LLM) el que decide cuándo llamar a cada
agente: el tutor en cada turno y el analista al terminar. Más adelante un
orquestador podrá tomar esas decisiones.
"""

from collections.abc import Callable, Iterator
from dataclasses import dataclass
from datetime import datetime

from academia.agents.analyst import AnalystAgent
from academia.agents.conversation import ConversationAgent
from academia.report import MessageAnalysis, SessionReport

# Se llama con (mensaje actual, total) para poder mostrar el progreso.
ProgressCallback = Callable[[int, int], None]


@dataclass(frozen=True)
class Turn:
    """A student message plus what the tutor had just said (useful context)."""

    tutor_context: str
    student_text: str


class TutoringSession:
    """Runs one practice session and produces the end-of-session report."""

    def __init__(self, tutor: ConversationAgent, analyst: AnalystAgent) -> None:
        self.tutor = tutor
        self.analyst = analyst
        self.started_at = datetime.now()
        # Guardamos los turnos aquí y no en el tutor: si el alumno reinicia
        # la conversación, el informe sigue incluyendo todo lo que escribió.
        self.turns: list[Turn] = []

    def start(self) -> Iterator[str]:
        """Let the tutor open the conversation."""
        return self.tutor.start()

    def send(self, student_text: str) -> Iterator[str]:
        """Pass the student's message to the tutor and stream the reply."""
        context = self.tutor.last_reply
        yield from self.tutor.reply(student_text)
        # Solo llegamos aquí si el tutor respondió bien.
        self.turns.append(Turn(tutor_context=context, student_text=student_text))

    def restart_conversation(self) -> Iterator[str]:
        """Start a new conversation in the same session (turns are kept)."""
        self.tutor.reset()
        return self.tutor.start()

    def finish(self, on_progress: ProgressCallback | None = None) -> SessionReport:
        """Delegate each student message to the analyst and build the report."""
        analyses: list[MessageAnalysis] = []
        for number, turn in enumerate(self.turns, start=1):
            if on_progress:
                on_progress(number, len(self.turns))
            analyses.append(self._analyze(turn))

        feedback = None
        if analyses:
            errors = [error for analysis in analyses for error in analysis.errors]
            try:
                feedback = self.analyst.give_feedback([t.student_text for t in self.turns], errors)
            except ValueError:
                pass  # Sin resumen: el informe sigue teniendo las correcciones.

        return SessionReport(
            language=self.tutor.language,
            level=self.tutor.level,
            started_at=self.started_at,
            finished_at=datetime.now(),
            analyses=tuple(analyses),
            feedback=feedback,
            category_labels=self.analyst.taxonomy.labels,
        )

    def _analyze(self, turn: Turn) -> MessageAnalysis:
        try:
            errors = self.analyst.analyze(turn.student_text, turn.tutor_context)
        except ValueError:
            # El modelo no devolvió el formato esperado: lo marcamos y seguimos.
            return MessageAnalysis(turn.student_text, errors=(), failed=True)
        return MessageAnalysis(turn.student_text, errors=tuple(errors))
