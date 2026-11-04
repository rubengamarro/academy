"""Gamification rules: XP rewards, levels, daily streaks and achievements.

Todo aquí son funciones puras (sin base de datos ni red): reciben números o
fechas y devuelven el resultado. Así las reglas del "juego" se entienden y se
prueban fácilmente, y la base de datos solo se encarga de guardar.
"""

from collections.abc import Callable, Iterable
from dataclasses import dataclass
from datetime import date, timedelta

# --- XP ----------------------------------------------------------------------------

# Cuánta experiencia da cada cosa. Se suman en la tabla xp_events.
XP_REWARDS = {
    "conversation_message": 10,  # por cada mensaje que escribes o dices en speaking
    "grammar_correct": 10,  # por cada ejercicio de gramática acertado
    "grammar_attempt": 2,  # por intentarlo, aunque falles
    "grammar_round": 0,  # la web da 10 por acierto + 2 por intento (se pasa `amount`)
    "writing_free": 20,  # por corregir un texto libre
    "writing_exam": 40,  # por un writing de examen
    "exam_completed": 60,  # por terminar un simulacro
}
DAILY_GOAL_XP = 50  # objetivo diario por defecto


@dataclass(frozen=True)
class LevelInfo:
    level: int
    xp_into_level: int  # XP ganada dentro del nivel actual
    xp_for_next: int  # XP que hace falta para pasar del nivel actual al siguiente

    @property
    def progress(self) -> float:
        """0.0 - 1.0, for the progress bar."""
        return self.xp_into_level / self.xp_for_next


def xp_needed(level: int) -> int:
    """XP to go from `level` to `level + 1`: 100, 150, 200... (each level is a bit longer)."""
    return 50 + 50 * level


def level_for(total_xp: int) -> LevelInfo:
    level, remaining = 1, max(total_xp, 0)
    while remaining >= xp_needed(level):
        remaining -= xp_needed(level)
        level += 1
    return LevelInfo(level=level, xp_into_level=remaining, xp_for_next=xp_needed(level))


# --- Racha -------------------------------------------------------------------------


def current_streak(active_days: Iterable[date], today: date) -> int:
    """Consecutive days with practice, ending today (or yesterday: the streak is still alive)."""
    days = set(active_days)
    day = today if today in days else today - timedelta(days=1)
    streak = 0
    while day in days:
        streak += 1
        day -= timedelta(days=1)
    return streak


def longest_streak(active_days: Iterable[date]) -> int:
    days = sorted(set(active_days))
    best = run = 0
    previous: date | None = None
    for day in days:
        run = run + 1 if previous and day - previous == timedelta(days=1) else 1
        best = max(best, run)
        previous = day
    return best


# --- Logros ------------------------------------------------------------------------


@dataclass(frozen=True)
class Stats:
    """Everything the achievements look at (per profile, all languages together)."""

    total_xp: int = 0
    current_streak: int = 0
    longest_streak: int = 0
    conversations: int = 0
    conversation_messages: int = 0
    grammar_correct: int = 0
    perfect_grammar_rounds: int = 0  # rondas de 5+ ejercicios sin fallar ninguno
    writings: int = 0
    exams: int = 0
    languages_started: int = 0


@dataclass(frozen=True)
class Achievement:
    code: str
    title: str
    description: str
    icon: str
    unlocked: Callable[[Stats], bool]


ACHIEVEMENTS: tuple[Achievement, ...] = (
    Achievement("first_steps", "Primeros pasos", "Gana tus primeros puntos de experiencia.",
                "🐾", lambda s: s.total_xp > 0),
    Achievement("first_chat", "Rompehielos", "Termina tu primera conversación.",
                "🧊", lambda s: s.conversations >= 1),
    Achievement("chatterbox", "Lengua suelta", "Envía 50 mensajes en conversaciones.",
                "💬", lambda s: s.conversation_messages >= 50),
    Achievement("grammar_10", "Cazaerrores", "Acierta 10 ejercicios de gramática.",
                "🎯", lambda s: s.grammar_correct >= 10),
    Achievement("perfect_round", "Ronda perfecta", "Haz una ronda de 5 ejercicios sin fallar.",
                "💯", lambda s: s.perfect_grammar_rounds >= 1),
    Achievement("first_writing", "Pluma afilada", "Corrige tu primer texto.",
                "✍️", lambda s: s.writings >= 1),
    Achievement("first_exam", "Valiente", "Termina tu primer simulacro de examen.",
                "🎓", lambda s: s.exams >= 1),
    Achievement("streak_3", "En racha", "Practica 3 días seguidos.",
                "🔥", lambda s: s.longest_streak >= 3),
    Achievement("streak_7", "Imparable", "Practica 7 días seguidos.",
                "🚀", lambda s: s.longest_streak >= 7),
    Achievement("xp_1000", "Mil puntos", "Consigue 1.000 XP.",
                "⭐", lambda s: s.total_xp >= 1000),
    Achievement("polyglot", "Políglota", "Empieza a aprender 2 idiomas.",
                "🌍", lambda s: s.languages_started >= 2),
)  # fmt: skip


def unlocked_achievements(stats: Stats) -> list[str]:
    """Codes of every achievement these stats deserve."""
    return [achievement.code for achievement in ACHIEVEMENTS if achievement.unlocked(stats)]
