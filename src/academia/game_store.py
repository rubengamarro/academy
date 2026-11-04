"""Profiles, courses, XP and achievements, stored in the same SQLite database.

Las reglas del juego (cuánta XP da cada cosa, niveles, rachas, logros) están
en `academia.gamification`; aquí solo se guardan y se consultan los datos.
"""

import sqlite3
from dataclasses import dataclass
from datetime import date, datetime

from academia.db import TABLES_WITH_PROFILE, Database
from academia.gamification import (
    ACHIEVEMENTS,
    DAILY_GOAL_XP,
    XP_REWARDS,
    Achievement,
    LevelInfo,
    Stats,
    current_streak,
    level_for,
    longest_streak,
    unlocked_achievements,
)


class NotFoundError(LookupError):
    """A profile or course does not exist."""


@dataclass(frozen=True)
class Profile:
    id: int
    name: str
    avatar: str
    native_language: str
    daily_goal_xp: int
    created_at: datetime


@dataclass(frozen=True)
class Course:
    profile_id: int
    language: str  # código del idioma ("en")
    level: str  # nivel MCER que eligió el alumno
    started_at: datetime


@dataclass(frozen=True)
class XpGain:
    """What happened after earning XP: the web uses it for the celebrations."""

    amount: int
    course_xp: int
    level_before: int
    level_after: int
    new_achievements: list[Achievement]

    @property
    def leveled_up(self) -> bool:
        return self.level_after > self.level_before


@dataclass(frozen=True)
class AchievementStatus:
    achievement: Achievement
    unlocked_at: datetime | None


@dataclass(frozen=True)
class Dashboard:
    """Everything the home screen of one course shows."""

    profile: Profile
    course: Course
    course_xp: int
    level: LevelInfo
    today_xp: int
    streak: int
    longest_streak: int
    achievements: list[AchievementStatus]


class GameStore:
    """Read and write the gamification data. Works on an open `Database`."""

    def __init__(self, db: Database) -> None:
        self.db = db
        self.connection = db.connection

    # --- Perfiles ------------------------------------------------------------------

    def create_profile(self, name: str, avatar: str, native_language: str = "Spanish") -> Profile:
        with self.connection:
            cursor = self.connection.execute(
                "INSERT INTO profiles (name, avatar, native_language, daily_goal_xp, created_at)"
                " VALUES (?, ?, ?, ?, ?)",
                (name, avatar, native_language, DAILY_GOAL_XP, datetime.now().isoformat()),
            )
            profile_id = int(cursor.lastrowid or 0)
            # El primer perfil "adopta" lo que se guardó antes de que existieran perfiles.
            if profile_id == self._first_profile_id():
                for table in TABLES_WITH_PROFILE:
                    self.connection.execute(
                        f"UPDATE {table} SET profile_id = ? WHERE profile_id IS NULL",
                        (profile_id,),
                    )
        return self.get_profile(profile_id)

    def _first_profile_id(self) -> int:
        return int(self.connection.execute("SELECT MIN(id) FROM profiles").fetchone()[0])

    def list_profiles(self) -> list[Profile]:
        rows = self.connection.execute("SELECT * FROM profiles ORDER BY id").fetchall()
        return [_profile(row) for row in rows]

    def get_profile(self, profile_id: int) -> Profile:
        row = self.connection.execute(
            "SELECT * FROM profiles WHERE id = ?", (profile_id,)
        ).fetchone()
        if row is None:
            raise NotFoundError(f"Profile {profile_id} does not exist.")
        return _profile(row)

    # --- Cursos (un idioma que el perfil está aprendiendo) -------------------------

    def start_course(self, profile_id: int, language: str, level: str) -> Course:
        """Start learning a language, or change the level of one already started."""
        self.get_profile(profile_id)
        with self.connection:
            self.connection.execute(
                "INSERT INTO courses (profile_id, language, level, started_at) VALUES (?, ?, ?, ?)"
                " ON CONFLICT (profile_id, language) DO UPDATE SET level = excluded.level",
                (profile_id, language, level, datetime.now().isoformat()),
            )
        self.check_achievements(profile_id)  # p. ej. "Políglota" al empezar el 2.º idioma
        return self.get_course(profile_id, language)

    def list_courses(self, profile_id: int) -> list[Course]:
        rows = self.connection.execute(
            "SELECT * FROM courses WHERE profile_id = ? ORDER BY started_at", (profile_id,)
        ).fetchall()
        return [_course(row) for row in rows]

    def get_course(self, profile_id: int, language: str) -> Course:
        row = self.connection.execute(
            "SELECT * FROM courses WHERE profile_id = ? AND language = ?", (profile_id, language)
        ).fetchone()
        if row is None:
            raise NotFoundError(f"Profile {profile_id} has not started {language!r}.")
        return _course(row)

    # --- XP ------------------------------------------------------------------------

    def course_xp(self, profile_id: int, language: str) -> int:
        row = self.connection.execute(
            "SELECT COALESCE(SUM(amount), 0) FROM xp_events WHERE profile_id = ? AND language = ?",
            (profile_id, language),
        ).fetchone()
        return int(row[0])

    def add_xp(
        self, profile_id: int, language: str, reason: str, times: int = 1, amount: int | None = None
    ) -> XpGain:
        """Give XP for `reason` (see XP_REWARDS) and report level-ups and new achievements."""
        if amount is None:
            amount = XP_REWARDS[reason] * times
        before = self.course_xp(profile_id, language)
        if amount > 0:
            with self.connection:
                self.connection.execute(
                    "INSERT INTO xp_events (profile_id, language, amount, reason, created_at)"
                    " VALUES (?, ?, ?, ?, ?)",
                    (profile_id, language, amount, reason, datetime.now().isoformat()),
                )
        return XpGain(
            amount=amount,
            course_xp=before + amount,
            level_before=level_for(before).level,
            level_after=level_for(before + amount).level,
            new_achievements=self.check_achievements(profile_id),
        )

    def active_days(self, profile_id: int) -> list[date]:
        rows = self.connection.execute(
            "SELECT DISTINCT substr(created_at, 1, 10) FROM xp_events WHERE profile_id = ?",
            (profile_id,),
        ).fetchall()
        return [date.fromisoformat(row[0]) for row in rows]

    def xp_on(self, profile_id: int, day: date) -> int:
        row = self.connection.execute(
            "SELECT COALESCE(SUM(amount), 0) FROM xp_events"
            " WHERE profile_id = ? AND substr(created_at, 1, 10) = ?",
            (profile_id, day.isoformat()),
        ).fetchone()
        return int(row[0])

    # --- Logros --------------------------------------------------------------------

    def stats(self, profile_id: int, today: date | None = None) -> Stats:
        """Count everything the achievements need, for one profile."""
        today = today or date.today()
        one = self._scalar
        days = self.active_days(profile_id)
        return Stats(
            total_xp=one("SELECT COALESCE(SUM(amount), 0) FROM xp_events WHERE profile_id = ?",
                         profile_id),
            current_streak=current_streak(days, today),
            longest_streak=longest_streak(days),
            conversations=one("SELECT COUNT(*) FROM sessions WHERE profile_id = ?", profile_id),
            conversation_messages=one(
                "SELECT COUNT(*) FROM messages m JOIN sessions s ON s.id = m.session_id"
                " WHERE s.profile_id = ?", profile_id),
            grammar_correct=one(
                "SELECT COUNT(*) FROM grammar_attempts WHERE profile_id = ? AND is_correct = 1",
                profile_id),
            # Una ronda = los intentos guardados juntos (mismo created_at).
            perfect_grammar_rounds=one(
                "SELECT COUNT(*) FROM (SELECT created_at FROM grammar_attempts"
                " WHERE profile_id = ? GROUP BY created_at"
                " HAVING COUNT(*) >= 5 AND SUM(is_correct) = COUNT(*))", profile_id),
            writings=one("SELECT COUNT(*) FROM xp_events WHERE profile_id = ?"
                         " AND reason IN ('writing_free', 'writing_exam')", profile_id),
            exams=one("SELECT COUNT(*) FROM xp_events WHERE profile_id = ?"
                      " AND reason = 'exam_completed'", profile_id),
            languages_started=one("SELECT COUNT(*) FROM courses WHERE profile_id = ?", profile_id),
        )  # fmt: skip

    def _scalar(self, sql: str, *params: object) -> int:
        return int(self.connection.execute(sql, params).fetchone()[0])

    def check_achievements(self, profile_id: int) -> list[Achievement]:
        """Unlock every achievement the profile now deserves; return only the new ones."""
        already = {
            row[0]
            for row in self.connection.execute(
                "SELECT code FROM achievements WHERE profile_id = ?", (profile_id,)
            )
        }
        new_codes = [c for c in unlocked_achievements(self.stats(profile_id)) if c not in already]
        if new_codes:
            now = datetime.now().isoformat()
            with self.connection:
                self.connection.executemany(
                    "INSERT INTO achievements (profile_id, code, unlocked_at) VALUES (?, ?, ?)",
                    [(profile_id, code, now) for code in new_codes],
                )
        return [a for a in ACHIEVEMENTS if a.code in new_codes]

    def achievement_status(self, profile_id: int) -> list[AchievementStatus]:
        unlocked = {
            row["code"]: datetime.fromisoformat(row["unlocked_at"])
            for row in self.connection.execute(
                "SELECT code, unlocked_at FROM achievements WHERE profile_id = ?", (profile_id,)
            )
        }
        return [AchievementStatus(a, unlocked.get(a.code)) for a in ACHIEVEMENTS]

    # --- Todo junto para la portada ------------------------------------------------

    def dashboard(self, profile_id: int, language: str, today: date | None = None) -> Dashboard:
        today = today or date.today()
        profile = self.get_profile(profile_id)
        course = self.get_course(profile_id, language)
        xp = self.course_xp(profile_id, language)
        days = self.active_days(profile_id)
        return Dashboard(
            profile=profile,
            course=course,
            course_xp=xp,
            level=level_for(xp),
            today_xp=self.xp_on(profile_id, today),
            streak=current_streak(days, today),
            longest_streak=longest_streak(days),
            achievements=self.achievement_status(profile_id),
        )


def _profile(row: sqlite3.Row) -> Profile:
    return Profile(
        id=row["id"],
        name=row["name"],
        avatar=row["avatar"],
        native_language=row["native_language"],
        daily_goal_xp=row["daily_goal_xp"],
        created_at=datetime.fromisoformat(row["created_at"]),
    )


def _course(row: sqlite3.Row) -> Course:
    return Course(
        profile_id=row["profile_id"],
        language=row["language"],
        level=row["level"],
        started_at=datetime.fromisoformat(row["started_at"]),
    )
