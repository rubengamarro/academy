"""Tests for profiles, courses, XP and achievements in SQLite (in memory)."""

import sqlite3
from collections.abc import Iterator
from datetime import date, datetime
from pathlib import Path

import pytest

from academia.db import Database, GrammarAttempt
from academia.game_store import GameStore, NotFoundError
from academia.report import MessageAnalysis, SessionReport


@pytest.fixture
def store() -> Iterator[GameStore]:
    with Database(":memory:") as db:
        yield GameStore(db)


def test_create_and_list_profiles(store: GameStore) -> None:
    ana = store.create_profile("Ana", "fox-orange")
    store.create_profile("Luis", "fox-blue", native_language="Catalan")

    assert [p.name for p in store.list_profiles()] == ["Ana", "Luis"]
    assert store.get_profile(ana.id).daily_goal_xp == 50
    with pytest.raises(NotFoundError):
        store.get_profile(99)


def test_first_profile_adopts_data_saved_before_profiles_existed(store: GameStore) -> None:
    report = SessionReport(
        "English",
        "B1",
        datetime(2026, 1, 1),
        datetime(2026, 1, 1),
        (MessageAnalysis("hi", ()),),
        None,
    )
    store.db.save_session(report)

    first = store.create_profile("Ana", "fox")
    store.create_profile("Luis", "fox")

    owners = store.connection.execute("SELECT profile_id FROM sessions").fetchall()
    assert [row[0] for row in owners] == [first.id]


def test_start_course_and_change_level(store: GameStore) -> None:
    ana = store.create_profile("Ana", "fox")

    store.start_course(ana.id, "en", "B1")
    store.start_course(ana.id, "en", "B2")  # mismo idioma: solo cambia el nivel

    assert [(c.language, c.level) for c in store.list_courses(ana.id)] == [("en", "B2")]
    with pytest.raises(NotFoundError):
        store.get_course(ana.id, "fr")


def test_add_xp_reports_level_up_and_new_achievements(store: GameStore) -> None:
    ana = store.create_profile("Ana", "fox")
    store.start_course(ana.id, "en", "B1")

    first = store.add_xp(ana.id, "en", "grammar_correct", times=9)  # 90 XP
    second = store.add_xp(ana.id, "en", "grammar_correct")  # 100 XP -> nivel 2

    assert first.amount == 90 and not first.leveled_up
    assert [a.code for a in first.new_achievements] == ["first_steps"]
    assert second.leveled_up and second.level_after == 2
    assert second.new_achievements == []  # "first_steps" ya estaba desbloqueado


def test_xp_is_counted_per_language(store: GameStore) -> None:
    ana = store.create_profile("Ana", "fox")
    store.add_xp(ana.id, "en", "writing_free")
    store.add_xp(ana.id, "fr", "exam_completed")

    assert store.course_xp(ana.id, "en") == 20
    assert store.course_xp(ana.id, "fr") == 60


def test_polyglot_unlocks_when_starting_a_second_language(store: GameStore) -> None:
    ana = store.create_profile("Ana", "fox")
    store.start_course(ana.id, "en", "B1")
    store.start_course(ana.id, "ca", "A2")

    unlocked = {s.achievement.code for s in store.achievement_status(ana.id) if s.unlocked_at}
    assert "polyglot" in unlocked


def test_perfect_grammar_round_is_detected(store: GameStore) -> None:
    ana = store.create_profile("Ana", "fox")
    attempt = GrammarAttempt("English", "B1", "article", "A ___.", "cat", "cat", True)
    store.db.save_grammar_attempts([attempt] * 5)
    store.connection.execute("UPDATE grammar_attempts SET profile_id = ?", (ana.id,))

    assert store.stats(ana.id).perfect_grammar_rounds == 1
    assert store.stats(ana.id).grammar_correct == 5


def test_dashboard(store: GameStore) -> None:
    ana = store.create_profile("Ana", "fox")
    store.start_course(ana.id, "en", "B1")
    store.add_xp(ana.id, "en", "exam_completed")

    dashboard = store.dashboard(ana.id, "en", today=date.today())

    assert dashboard.course_xp == 60
    assert dashboard.level.level == 1 and dashboard.level.xp_into_level == 60
    assert dashboard.today_xp == 60
    assert dashboard.streak == 1
    assert any(s.unlocked_at for s in dashboard.achievements)


def test_old_databases_get_the_profile_column(tmp_path: Path) -> None:
    path = tmp_path / "old.db"
    old = sqlite3.connect(path)
    old.execute("CREATE TABLE sessions (id INTEGER PRIMARY KEY, language TEXT, level TEXT,"
                " started_at TEXT, finished_at TEXT, summary TEXT)")  # fmt: skip
    old.close()

    with Database(path) as db:
        columns = {row["name"] for row in db.connection.execute("PRAGMA table_info(sessions)")}

    assert "profile_id" in columns
