"""Tests for background jobs and the characters skill."""

import threading
import time

from academia.api.jobs import Job, JobManager
from academia.characters import load_cast
from academia.languages import get_language


def wait_for(job: Job, timeout: float = 5) -> dict:
    deadline = time.time() + timeout
    while time.time() < deadline:
        snapshot = job.snapshot()
        if snapshot["status"] in ("done", "error", "cancelled"):
            return snapshot
        time.sleep(0.02)
    raise AssertionError("job did not finish")


def test_job_runs_and_reports_progress() -> None:
    manager = JobManager()

    def task(report):  # noqa: ANN001, ANN202
        report(0.5, "a mitad")
        return {"answer": 42}

    job = manager.submit(task)
    result = wait_for(job)

    assert result["status"] == "done" and result["result"] == {"answer": 42}
    assert result["progress"] == 1.0
    assert result["message"] == "a mitad"  # el último mensaje que envió la tarea
    assert manager.get(job.id) is job


def test_job_errors_are_captured() -> None:
    manager = JobManager()

    def broken(report):  # noqa: ANN001, ANN202
        raise RuntimeError("se rompió")

    result = wait_for(manager.submit(broken))

    assert result["status"] == "error"
    assert result["error"] == "RuntimeError: se rompió"


def test_queued_jobs_know_how_many_are_ahead_and_can_be_cancelled() -> None:
    manager = JobManager()
    gate = threading.Event()
    ran: list[str] = []

    def slow(report):  # noqa: ANN001, ANN202
        gate.wait(5)
        ran.append("slow")

    def quick(report):  # noqa: ANN001, ANN202
        ran.append("quick")

    first = manager.submit(slow)
    second = manager.submit(quick)
    third = manager.submit(quick)

    assert manager.snapshot(third.id)["ahead"] == 2
    assert manager.cancel(second.id)
    assert manager.snapshot(third.id)["ahead"] == 1  # el cancelado ya no cuenta
    gate.set()

    assert wait_for(third)["status"] == "done"
    assert wait_for(first)["status"] == "done"
    assert second.snapshot()["status"] == "cancelled"
    assert ran == ["slow", "quick"]  # el cancelado no llegó a ejecutarse


def test_a_running_job_stops_at_its_next_progress_report() -> None:
    manager = JobManager()
    started = threading.Event()
    gate = threading.Event()

    def task(report):  # noqa: ANN001, ANN202
        started.set()
        gate.wait(5)
        report(0.5, "sigo")  # aquí se entera de que lo han cancelado
        return "no debería llegar"

    job = manager.submit(task)
    started.wait(5)
    manager.cancel(job.id)
    gate.set()

    result = wait_for(job)
    assert result["status"] == "cancelled" and result["result"] is None


def test_a_job_cancelled_during_its_last_step_gives_no_result() -> None:
    manager = JobManager()
    started = threading.Event()
    gate = threading.Event()

    def task(report):  # noqa: ANN001, ANN202
        started.set()
        gate.wait(5)  # p. ej. la llamada al modelo, que no se puede cortar
        return "resultado que ya nadie quiere"

    job = manager.submit(task)
    started.wait(5)
    manager.cancel(job.id)
    gate.set()

    assert wait_for(job)["status"] == "cancelled"


def test_cast_has_characters_and_topics() -> None:
    cast = load_cast()

    barista = cast.character("barista")
    assert barista.name == "Leo" and barista.title
    assert {topic.id for topic in cast.topics} >= {"free", "travel", "food"}
    assert len({c.id for c in cast.characters}) == len(cast.characters)


def test_scenarios_mention_the_character_and_the_mascot() -> None:
    cast = load_cast()

    character = cast.character_scenario(cast.character("interviewer"))
    mascot = cast.mascot_scenario(get_language("ca"), cast.topic("food"))

    assert "Grant" in character and "Stay in character" in character
    assert "Pere" in mascot and "Catalan donkey" in mascot and "food" in mascot


def test_every_character_has_a_personality_in_its_scenario() -> None:
    cast = load_cast()

    for character in cast.characters:
        assert character.personality, f"{character.id} has no personality"
        assert character.personality in cast.character_scenario(character)


def test_role_play_rules_no_longer_force_a_question() -> None:
    # Con "Always end with a question" el modelo sonaba robótico (prueba de Rubén con Leo).
    assert "Always end with a question" not in load_cast().instructions
