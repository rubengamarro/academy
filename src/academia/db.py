"""SQLite persistence: the academy's long-term memory.

Los agentes no recuerdan nada entre ejecuciones. Guardando sesiones, errores
y resultados en una base de datos, la app puede personalizar lo que ofrece
(p. ej. ejercicios de gramática sobre los errores que más repites).

SQLite viene incluido en Python y guarda todo en un único archivo, así que
no necesita servidor ni Docker.
"""

import json
import sqlite3
from dataclasses import asdict, dataclass
from datetime import datetime
from pathlib import Path
from types import TracebackType
from typing import Any

from academia.agents.analyst import LanguageError
from academia.agents.examiner import WritingEvaluation
from academia.report import SessionReport

SCHEMA = """
CREATE TABLE IF NOT EXISTS sessions (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    language    TEXT NOT NULL,
    level       TEXT NOT NULL,
    started_at  TEXT NOT NULL,
    finished_at TEXT NOT NULL,
    summary     TEXT NOT NULL DEFAULT ''
);

CREATE TABLE IF NOT EXISTS messages (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    session_id      INTEGER NOT NULL REFERENCES sessions(id) ON DELETE CASCADE,
    position        INTEGER NOT NULL,
    text            TEXT NOT NULL,
    analysis_failed INTEGER NOT NULL DEFAULT 0
);

CREATE TABLE IF NOT EXISTS errors (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    message_id  INTEGER NOT NULL REFERENCES messages(id) ON DELETE CASCADE,
    original    TEXT NOT NULL,
    correction  TEXT NOT NULL,
    explanation TEXT NOT NULL,
    category    TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS writing_evaluations (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    created_at      TEXT NOT NULL,
    exam            TEXT NOT NULL,
    task            TEXT NOT NULL,
    text            TEXT NOT NULL,
    word_count      INTEGER NOT NULL,
    final_score     REAL NOT NULL,
    max_final_score REAL NOT NULL,
    criteria_json   TEXT NOT NULL,
    summary         TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS grammar_attempts (
    id             INTEGER PRIMARY KEY AUTOINCREMENT,
    created_at     TEXT NOT NULL,
    language       TEXT NOT NULL,
    level          TEXT NOT NULL,
    category       TEXT NOT NULL,
    sentence       TEXT NOT NULL,
    correct_answer TEXT NOT NULL,
    given_answer   TEXT NOT NULL,
    is_correct     INTEGER NOT NULL
);

-- Fase 7: perfiles y gamificación (los usa academia.game_store)

CREATE TABLE IF NOT EXISTS profiles (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    name            TEXT NOT NULL,
    avatar          TEXT NOT NULL,
    native_language TEXT NOT NULL DEFAULT 'Spanish',
    daily_goal_xp   INTEGER NOT NULL DEFAULT 50,
    created_at      TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS courses (
    profile_id INTEGER NOT NULL REFERENCES profiles(id) ON DELETE CASCADE,
    language   TEXT NOT NULL,
    level      TEXT NOT NULL,
    started_at TEXT NOT NULL,
    PRIMARY KEY (profile_id, language)
);

CREATE TABLE IF NOT EXISTS xp_events (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    profile_id INTEGER NOT NULL REFERENCES profiles(id) ON DELETE CASCADE,
    language   TEXT NOT NULL,
    amount     INTEGER NOT NULL,
    reason     TEXT NOT NULL,
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS mock_exams (
    id           INTEGER PRIMARY KEY AUTOINCREMENT,
    profile_id   INTEGER REFERENCES profiles(id) ON DELETE CASCADE,
    language     TEXT NOT NULL,
    level        TEXT NOT NULL,
    created_at   TEXT NOT NULL,
    content_json TEXT NOT NULL,  -- preguntas Y respuestas (las respuestas no salen a la web)
    score        INTEGER,
    max_score    INTEGER,
    submitted_at TEXT
);

CREATE TABLE IF NOT EXISTS achievements (
    profile_id  INTEGER NOT NULL REFERENCES profiles(id) ON DELETE CASCADE,
    code        TEXT NOT NULL,
    unlocked_at TEXT NOT NULL,
    PRIMARY KEY (profile_id, code)
);
"""

# Tablas creadas antes de que existieran los perfiles: les añadimos la columna.
TABLES_WITH_PROFILE = ("sessions", "grammar_attempts", "writing_evaluations")


@dataclass(frozen=True)
class GrammarAttempt:
    """One answered grammar exercise."""

    language: str
    level: str
    category: str
    sentence: str
    correct_answer: str
    given_answer: str
    is_correct: bool


@dataclass(frozen=True)
class EvaluationSummary:
    created_at: datetime
    exam: str
    final_score: float
    max_final_score: float


@dataclass(frozen=True)
class Progress:
    """Everything the progress screen shows for one language."""

    language: str
    sessions: int
    messages: int
    errors_by_category: dict[str, int]
    grammar_by_category: dict[str, tuple[int, int]]  # categoría -> (aciertos, total)
    evaluations: list[EvaluationSummary]


class Database:
    """Small wrapper around a SQLite connection. Use it as a context manager."""

    def __init__(self, path: str | Path) -> None:
        if str(path) != ":memory:":
            Path(path).parent.mkdir(parents=True, exist_ok=True)
        # check_same_thread=False: FastAPI puede abrir la conexión en un hilo (la
        # dependencia) y usarla en otro (la ruta). Es seguro porque cada petición
        # tiene su propia conexión y nunca la usan dos hilos a la vez.
        self.connection = sqlite3.connect(path, check_same_thread=False)
        self.connection.row_factory = sqlite3.Row  # filas accesibles por nombre de columna
        self.connection.execute("PRAGMA foreign_keys = ON")
        # Crear las tablas si no existen: así la primera ejecución "instala" la base.
        self.connection.executescript(SCHEMA)
        self._migrate()

    def _migrate(self) -> None:
        """Bring an older database up to date without losing its data.

        Migración: `CREATE TABLE IF NOT EXISTS` no modifica tablas que ya
        existen, así que las columnas nuevas hay que añadirlas a mano.
        """
        for table in TABLES_WITH_PROFILE:
            columns = {
                row["name"] for row in self.connection.execute(f"PRAGMA table_info({table})")
            }
            if "profile_id" not in columns:
                self.connection.execute(
                    f"ALTER TABLE {table} ADD COLUMN profile_id INTEGER REFERENCES profiles(id)"
                )
        self.connection.commit()

    def __enter__(self) -> "Database":
        return self

    def __exit__(
        self,
        exc_type: type[BaseException] | None,
        exc: BaseException | None,
        traceback: TracebackType | None,
    ) -> None:
        self.close()

    def close(self) -> None:
        self.connection.close()

    # --- Guardar -------------------------------------------------------------------
    # `profile_id` es opcional: los scripts de terminal no tienen perfiles; la web sí.

    def save_session(self, report: SessionReport, profile_id: int | None = None) -> int:
        """Store a conversation session with its messages and errors. Returns its id."""
        # `with connection`: todo se guarda junto o, si algo falla, nada (transacción).
        with self.connection:
            cursor = self.connection.execute(
                "INSERT INTO sessions"
                " (language, level, started_at, finished_at, summary, profile_id)"
                " VALUES (?, ?, ?, ?, ?, ?)",
                (
                    report.language,
                    report.level,
                    report.started_at.isoformat(),
                    report.finished_at.isoformat(),
                    report.feedback.summary if report.feedback else "",
                    profile_id,
                ),
            )
            session_id = int(cursor.lastrowid or 0)
            for position, analysis in enumerate(report.analyses, start=1):
                cursor = self.connection.execute(
                    "INSERT INTO messages (session_id, position, text, analysis_failed)"
                    " VALUES (?, ?, ?, ?)",
                    (session_id, position, analysis.student_text, int(analysis.failed)),
                )
                message_id = cursor.lastrowid
                self.connection.executemany(
                    "INSERT INTO errors (message_id, original, correction, explanation, category)"
                    " VALUES (?, ?, ?, ?, ?)",
                    [
                        (message_id, e.original, e.correction, e.explanation, e.category)
                        for e in analysis.errors
                    ],
                )
        return session_id

    def save_evaluation(
        self,
        evaluation: WritingEvaluation,
        text: str,
        task: str = "",
        profile_id: int | None = None,
    ) -> int:
        """Store a graded writing. Returns its id."""
        with self.connection:
            cursor = self.connection.execute(
                "INSERT INTO writing_evaluations (created_at, exam, task, text, word_count,"
                " final_score, max_final_score, criteria_json, summary, profile_id)"
                " VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                (
                    datetime.now().isoformat(),
                    evaluation.exam,
                    task,
                    text,
                    evaluation.word_count,
                    evaluation.final_score,
                    evaluation.max_final_score,
                    json.dumps([asdict(c) for c in evaluation.criteria], ensure_ascii=False),
                    evaluation.summary,
                    profile_id,
                ),
            )
        return int(cursor.lastrowid or 0)

    def save_grammar_attempts(
        self, attempts: list[GrammarAttempt], profile_id: int | None = None
    ) -> None:
        now = datetime.now().isoformat()
        with self.connection:
            self.connection.executemany(
                "INSERT INTO grammar_attempts (created_at, language, level, category, sentence,"
                " correct_answer, given_answer, is_correct, profile_id)"
                " VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
                [
                    (
                        now,
                        a.language,
                        a.level,
                        a.category,
                        a.sentence,
                        a.correct_answer,
                        a.given_answer,
                        int(a.is_correct),
                        profile_id,
                    )
                    for a in attempts
                ],
            )

    # --- Simulacros de examen -------------------------------------------------------

    def save_mock_exam(
        self, profile_id: int | None, language: str, level: str, content: dict[str, Any]
    ) -> int:
        with self.connection:
            cursor = self.connection.execute(
                "INSERT INTO mock_exams (profile_id, language, level, created_at, content_json)"
                " VALUES (?, ?, ?, ?, ?)",
                (profile_id, language, level, datetime.now().isoformat(), json.dumps(content)),
            )
        return int(cursor.lastrowid or 0)

    def get_mock_exam(self, exam_id: int) -> sqlite3.Row | None:
        return self.connection.execute(
            "SELECT * FROM mock_exams WHERE id = ?", (exam_id,)
        ).fetchone()

    def submit_mock_exam(self, exam_id: int, score: int, max_score: int) -> None:
        with self.connection:
            self.connection.execute(
                "UPDATE mock_exams SET score = ?, max_score = ?, submitted_at = ? WHERE id = ?",
                (score, max_score, datetime.now().isoformat(), exam_id),
            )

    def mock_exam_history(
        self, profile_id: int, language: str, limit: int = 10
    ) -> list[sqlite3.Row]:
        return self.connection.execute(
            "SELECT id, level, created_at, score, max_score, submitted_at FROM mock_exams"
            " WHERE profile_id = ? AND lower(language) = lower(?) AND submitted_at IS NOT NULL"
            " ORDER BY id DESC LIMIT ?",
            (profile_id, language, limit),
        ).fetchall()

    # --- Consultar -----------------------------------------------------------------
    # Comparamos el idioma con lower() para que "English" y "english" sean lo mismo.
    # Filtro de perfil: "(? IS NULL OR profile_id = ?)" -> sin perfil, se cuenta todo.

    def error_counts(self, language: str, profile_id: int | None = None) -> dict[str, int]:
        """How many conversation errors per category, most frequent first."""
        rows = self.connection.execute(
            """
            SELECT e.category, COUNT(*) AS total
            FROM errors e
            JOIN messages m ON m.id = e.message_id
            JOIN sessions s ON s.id = m.session_id
            WHERE lower(s.language) = lower(?) AND (? IS NULL OR s.profile_id = ?)
            GROUP BY e.category
            ORDER BY total DESC, e.category
            """,
            (language, profile_id, profile_id),
        ).fetchall()
        return {row["category"]: row["total"] for row in rows}

    def weakest_category(
        self,
        language: str,
        exclude: tuple[str, ...] = ("other",),
        profile_id: int | None = None,
    ) -> str | None:
        """The category the student gets wrong most often (None if there is no data yet)."""
        for category in self.error_counts(language, profile_id):
            if category not in exclude:
                return category
        return None

    def recent_errors(
        self, language: str, category: str, limit: int = 5, profile_id: int | None = None
    ) -> list[LanguageError]:
        """The student's latest mistakes of one category (newest first)."""
        rows = self.connection.execute(
            """
            SELECT e.original, e.correction, e.explanation, e.category
            FROM errors e
            JOIN messages m ON m.id = e.message_id
            JOIN sessions s ON s.id = m.session_id
            WHERE lower(s.language) = lower(?) AND e.category = ?
              AND (? IS NULL OR s.profile_id = ?)
            ORDER BY e.id DESC
            LIMIT ?
            """,
            (language, category, profile_id, profile_id, limit),
        ).fetchall()
        return [LanguageError(**dict(row)) for row in rows]

    def grammar_stats(
        self, language: str, profile_id: int | None = None
    ) -> dict[str, tuple[int, int]]:
        """Per category: (correct answers, total answers) in grammar exercises."""
        rows = self.connection.execute(
            """
            SELECT category, SUM(is_correct) AS correct, COUNT(*) AS total
            FROM grammar_attempts
            WHERE lower(language) = lower(?) AND (? IS NULL OR profile_id = ?)
            GROUP BY category
            ORDER BY total DESC, category
            """,
            (language, profile_id, profile_id),
        ).fetchall()
        return {row["category"]: (row["correct"], row["total"]) for row in rows}

    def recent_evaluations(
        self, limit: int = 5, profile_id: int | None = None
    ) -> list[EvaluationSummary]:
        rows = self.connection.execute(
            "SELECT created_at, exam, final_score, max_final_score FROM writing_evaluations"
            " WHERE (? IS NULL OR profile_id = ?) ORDER BY id DESC LIMIT ?",
            (profile_id, profile_id, limit),
        ).fetchall()
        return [
            EvaluationSummary(
                created_at=datetime.fromisoformat(row["created_at"]),
                exam=row["exam"],
                final_score=row["final_score"],
                max_final_score=row["max_final_score"],
            )
            for row in rows
        ]

    def progress(self, language: str, profile_id: int | None = None) -> Progress:
        counts = self.connection.execute(
            """
            SELECT COUNT(DISTINCT s.id) AS sessions, COUNT(m.id) AS messages
            FROM sessions s LEFT JOIN messages m ON m.session_id = s.id
            WHERE lower(s.language) = lower(?) AND (? IS NULL OR s.profile_id = ?)
            """,
            (language, profile_id, profile_id),
        ).fetchone()
        return Progress(
            language=language,
            sessions=counts["sessions"],
            messages=counts["messages"],
            errors_by_category=self.error_counts(language, profile_id),
            grammar_by_category=self.grammar_stats(language, profile_id),
            evaluations=self.recent_evaluations(profile_id=profile_id),
        )
