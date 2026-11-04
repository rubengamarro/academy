"""Tests for the pure gamification rules."""

from datetime import date

import pytest

from academia.gamification import (
    Stats,
    current_streak,
    level_for,
    longest_streak,
    unlocked_achievements,
    xp_needed,
)

TODAY = date(2026, 11, 4)


def days(*offsets: int) -> list[date]:
    """Dates `offset` days before TODAY."""
    return [date.fromordinal(TODAY.toordinal() - offset) for offset in offsets]


def test_each_level_needs_more_xp() -> None:
    assert [xp_needed(level) for level in (1, 2, 3)] == [100, 150, 200]


@pytest.mark.parametrize(
    ("xp", "level", "into", "needed"),
    [(0, 1, 0, 100), (99, 1, 99, 100), (100, 2, 0, 150), (260, 3, 10, 200), (-5, 1, 0, 100)],
)
def test_level_for(xp: int, level: int, into: int, needed: int) -> None:
    info = level_for(xp)

    assert (info.level, info.xp_into_level, info.xp_for_next) == (level, into, needed)
    assert 0 <= info.progress < 1


def test_streak_counts_consecutive_days_up_to_today() -> None:
    assert current_streak(days(0, 1, 2, 4), TODAY) == 3


def test_streak_is_still_alive_if_you_practised_yesterday() -> None:
    assert current_streak(days(1, 2), TODAY) == 2


def test_streak_is_lost_after_a_day_without_practice() -> None:
    assert current_streak(days(2, 3), TODAY) == 0
    assert current_streak([], TODAY) == 0


def test_longest_streak() -> None:
    assert longest_streak(days(0, 1, 5, 6, 7, 8, 20)) == 4
    assert longest_streak([]) == 0


def test_achievements_follow_the_stats() -> None:
    assert unlocked_achievements(Stats()) == []

    unlocked = unlocked_achievements(
        Stats(total_xp=1200, conversations=1, longest_streak=3, languages_started=2)
    )

    assert set(unlocked) == {"first_steps", "first_chat", "streak_3", "xp_1000", "polyglot"}
