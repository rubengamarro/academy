"""Tests for the web API with FastAPI's TestClient and a temporary database."""

import time
from collections.abc import Iterator
from pathlib import Path

import pytest

pytest.importorskip("fastapi")  # la API es opcional: pip install -e ".[api]"

from fakes import FakeLLM, ScriptedAgentLLM, text_block, tool_use_block  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from academia.api.app import create_app  # noqa: E402
from academia.config import Settings  # noqa: E402


@pytest.fixture
def client(tmp_path: Path) -> Iterator[TestClient]:
    settings = Settings("http://localhost:11434", "ollama", "qwen3:8b", str(tmp_path / "test.db"))
    with TestClient(create_app(settings)) as test_client:
        yield test_client


def new_profile(client: TestClient, name: str = "Ana") -> int:
    response = client.post("/api/profiles", json={"name": name, "avatar": "fox-orange"})
    assert response.status_code == 201
    return int(response.json()["id"])


def test_health(client: TestClient) -> None:
    assert client.get("/api/health").json() == {
        "status": "ok",
        "llm_model": "qwen3:8b",
        "llm_provider": "ollama",
        "llm_local": True,
    }


def test_languages_include_mascots(client: TestClient) -> None:
    languages = {item["code"]: item for item in client.get("/api/languages").json()}

    assert languages["en"]["mascot"] == "bulldog"
    assert languages["ca"]["mascot"] == "donkey"
    assert languages["en"]["exam_skills"] and not languages["fr"]["exam_skills"]


def test_create_and_list_profiles(client: TestClient) -> None:
    ana = new_profile(client, "Ana")
    new_profile(client, "Luis")

    profiles = client.get("/api/profiles").json()

    assert [p["name"] for p in profiles] == ["Ana", "Luis"]
    assert client.get(f"/api/profiles/{ana}").json()["courses"] == []


def test_profile_validation(client: TestClient) -> None:
    assert client.post("/api/profiles", json={"name": "", "avatar": "x"}).status_code == 422
    assert client.get("/api/profiles/999").status_code == 404


def test_start_course_and_dashboard(client: TestClient) -> None:
    ana = new_profile(client)

    started = client.post(
        f"/api/profiles/{ana}/courses", json={"language": "English", "level": "B2"}
    )
    dashboard = client.get(f"/api/profiles/{ana}/courses/en/dashboard").json()

    assert started.status_code == 201 and started.json()["language"] == "en"
    assert dashboard["language"]["mascot_name"] == "Winston"
    assert dashboard["cefr_level"] == "B2"
    assert dashboard["level"] == {"level": 1, "xp_into_level": 0, "xp_for_next": 100, "progress": 0}
    assert dashboard["streak"] == 0 and dashboard["daily_goal_xp"] == 50
    assert all(a["unlocked_at"] is None for a in dashboard["achievements"])


def test_tutor_uses_tools_and_returns_buttons(client: TestClient) -> None:
    ana = new_profile(client)
    client.post(f"/api/profiles/{ana}/courses", json={"language": "en"})
    llm = ScriptedAgentLLM(
        [tool_use_block("get_progress", "c1")],
        [
            tool_use_block(
                "open_activity", "c2", section="practice", label="¡A practicar!", focus="article"
            )
        ],
        [text_block("Te recomiendo los artículos.")],
    )
    client.app.state.llm = llm  # type: ignore[attr-defined]

    response = client.post(f"/api/tutor/{ana}/en/messages", json={"message": "¿Qué hago?"})

    assert response.status_code == 200
    assert response.json() == {
        "reply": "Te recomiendo los artículos.",
        "actions": [{"section": "practice", "label": "¡A practicar!", "focus": "article"}],
        "tools_used": ["get_progress", "open_activity"],
    }
    assert "Félix" in llm.requests[0]["system"]
    assert {tool["name"] for tool in llm.requests[0]["tools"]} == {
        "get_progress",
        "open_activity",
        "list_exams",
    }


def test_tutor_remembers_until_reset(client: TestClient) -> None:
    ana = new_profile(client)
    client.post(f"/api/profiles/{ana}/courses", json={"language": "fr"})
    llm = ScriptedAgentLLM([text_block("Uno")], [text_block("Dos")], [text_block("Tres")])
    client.app.state.llm = llm  # type: ignore[attr-defined]

    client.post(f"/api/tutor/{ana}/fr/messages", json={"message": "a"})
    client.post(f"/api/tutor/{ana}/fr/messages", json={"message": "b"})
    assert len(llm.requests[1]["messages"]) == 3  # a, Uno, b
    assert client.delete(f"/api/tutor/{ana}/fr").status_code == 204
    client.post(f"/api/tutor/{ana}/fr/messages", json={"message": "c"})

    assert len(llm.requests[2]["messages"]) == 1
    # El francés no tiene exámenes oficiales: Félix no recibe list_exams.
    assert "list_exams" not in {tool["name"] for tool in llm.requests[2]["tools"]}


def test_tutor_needs_a_course(client: TestClient) -> None:
    ana = new_profile(client)

    response = client.post(f"/api/tutor/{ana}/en/messages", json={"message": "hola"})

    assert response.status_code == 404


def poll_job(client: TestClient, job_id: str) -> dict:
    for _ in range(250):
        job = client.get(f"/api/jobs/{job_id}").json()
        if job["status"] in ("done", "error"):
            return job
        time.sleep(0.02)
    raise AssertionError("job did not finish")


def test_speaking_cast(client: TestClient) -> None:
    cast = client.get("/api/speaking/cast").json()

    assert "barista" in {c["id"] for c in cast["characters"]}
    assert "free" in {t["id"] for t in cast["topics"]}


def test_speaking_conversation_report_and_xp(client: TestClient) -> None:
    ana = new_profile(client)
    client.post(f"/api/profiles/{ana}/courses", json={"language": "en"})
    error = {"original": "go", "correction": "went", "explanation": "x", "category": "verb_tense"}
    feedback = {"summary": "Bien.", "strengths": ["Fluidez"], "tips": []}
    client.app.state.llm = FakeLLM(tool_results=[{"errors": [error]}, feedback])  # type: ignore[attr-defined]

    started = client.post(
        "/api/speaking/sessions",
        json={"profile_id": ana, "language": "en", "character_id": "barista"},
    ).json()
    session = started["session_id"]
    greeting = client.post(f"/api/speaking/sessions/{session}/start").text
    reply = client.post(f"/api/speaking/sessions/{session}/messages", json={"text": "I go"}).text
    job = client.post(f"/api/speaking/sessions/{session}/finish").json()
    result = poll_job(client, job["job_id"])["result"]

    assert started["partner"]["name"] == "Leo"
    assert greeting == reply == "Hello there!"
    assert result["report"]["total_errors"] == 1
    assert result["report"]["messages"][0]["errors"][0]["label"] == "Tiempo verbal"
    assert result["xp"]["amount"] == 10
    assert client.get(f"/api/profiles/{ana}/courses/en/dashboard").json()["xp"] == 10


def test_speaking_free_talk_with_the_mascot(client: TestClient) -> None:
    ana = new_profile(client)
    client.post(f"/api/profiles/{ana}/courses", json={"language": "ca"})

    started = client.post(
        "/api/speaking/sessions", json={"profile_id": ana, "language": "ca", "topic_id": "food"}
    ).json()

    assert started["partner"]["kind"] == "mascot" and started["partner"]["name"] == "Pere"
    assert client.post("/api/speaking/sessions/nope/start").status_code == 404


class FakeVoice:
    def transcribe(self, file, language):  # noqa: ANN001, ANN201
        return f"heard {language.code}: {file.read().decode()}"

    def synthesize(self, text, language, slow=False):  # noqa: ANN001, ANN201
        return b"RIFF" + text.encode()


def test_speech_endpoints(client: TestClient) -> None:
    client.app.state.voice = FakeVoice()  # type: ignore[attr-defined]

    heard = client.post(
        "/api/speech/transcribe",
        files={"audio": ("rec.webm", b"hello", "audio/webm")},
        data={"language": "en"},
    ).json()
    audio = client.post("/api/speech/synthesize", json={"language": "fr", "text": "Bonjour"})

    assert heard == {"text": "heard en: hello"}
    assert audio.headers["content-type"] == "audio/wav" and audio.content == b"RIFFBonjour"


def test_writing_exams_by_language(client: TestClient) -> None:
    english = client.get("/api/writing/exams", params={"language": "en"}).json()
    french = client.get("/api/writing/exams", params={"language": "fr"}).json()

    assert {e["skill"] for e in english} == {
        "exam-b2-first-writing",
        "exam-c1-advanced-writing",
        "exam-ielts-writing-task2",
    }
    assert english[0]["tasks"] and french == []


def test_free_writing_job(client: TestClient) -> None:
    ana = new_profile(client)
    client.post(f"/api/profiles/{ana}/courses", json={"language": "en"})
    go = {"original": "go", "correction": "went", "explanation": "x", "category": "verb_tense"}
    client.app.state.llm = FakeLLM(tool_results=[{"errors": [go]}, {}])  # type: ignore[attr-defined]

    job = client.post(
        "/api/writing/free",
        json={"profile_id": ana, "language": "en", "text": "Yesterday I go home."},
    ).json()
    result = poll_job(client, job["job_id"])["result"]

    assert result["errors"][0]["start"] == 12 and result["errors"][0]["label"] == "Tiempo verbal"
    assert result["xp"]["amount"] == 20
    # Los errores del writing cuentan como puntos débiles (para la gramática).
    progress = client.get(f"/api/profiles/{ana}/courses/en/dashboard").json()
    assert progress["xp"] == 20


def test_exam_writing_job(client: TestClient) -> None:
    ana = new_profile(client)
    client.post(f"/api/profiles/{ana}/courses", json={"language": "en"})
    criteria = ["content", "communicative_achievement", "organisation", "language"]
    marks = {c: {"comment": "Bien.", "score": 4} for c in criteria}
    client.app.state.llm = FakeLLM(tool_results=[{**marks, "summary": "Ok", "improvements": []}])  # type: ignore[attr-defined]

    job = client.post(
        "/api/writing/exam",
        json={
            "profile_id": ana,
            "language": "en",
            "exam": "exam-b2-first-writing",
            "text": "My essay.",
        },
    ).json()
    result = poll_job(client, job["job_id"])["result"]
    wrong_exam = client.post(
        "/api/writing/exam",
        json={"profile_id": ana, "language": "en", "exam": "exam-made-up", "text": "My essay."},
    )

    assert result["final_score"] == 16 and result["xp"]["amount"] == 40
    assert wrong_exam.status_code == 400


def test_practice_categories_show_weak_points(client: TestClient) -> None:
    ana = new_profile(client)
    client.post(f"/api/profiles/{ana}/courses", json={"language": "en"})

    data = client.get(
        "/api/practice/categories", params={"profile_id": ana, "language": "en"}
    ).json()

    codes = [c["code"] for c in data["categories"]]
    assert "verb_tense" in codes and "other" not in codes
    assert data["recommended"] is None  # aún no hay errores


def test_grammar_exercises_and_results(client: TestClient) -> None:
    ana = new_profile(client)
    client.post(f"/api/profiles/{ana}/courses", json={"language": "en"})
    item = {
        "full_sentence": "I went.",
        "sentence": "I ___.",
        "options": ["went", "go"],
        "answer": "went",
        "explanation": "x",
    }
    client.app.state.llm = FakeLLM(tool_results=[{"exercises": [item] * 3}])  # type: ignore[attr-defined]

    job = client.post(
        "/api/practice/grammar",
        json={"profile_id": ana, "language": "en", "category": "verb_tense"},
    ).json()
    created = poll_job(client, job["job_id"])["result"]
    answers = [
        {
            "sentence": "I ___.",
            "correct_answer": "went",
            "given_answer": "went",
            "is_correct": True,
        },
        {"sentence": "I ___.", "correct_answer": "went", "given_answer": "go", "is_correct": False},
    ]
    gain = client.post(
        "/api/practice/grammar/results",
        json={"profile_id": ana, "language": "en", "category": "verb_tense", "answers": answers},
    ).json()

    assert created["label"] == "Tiempo verbal" and len(created["exercises"]) == 3
    assert gain["amount"] == 14  # 1 acierto x 10 + 2 intentos x 2
    stats = client.get(
        "/api/practice/categories", params={"profile_id": ana, "language": "en"}
    ).json()
    tense = next(c for c in stats["categories"] if c["code"] == "verb_tense")
    assert (tense["correct"], tense["total"]) == (1, 2)


def test_mock_exam_hides_answers_and_grades_on_the_server(client: TestClient) -> None:
    ana = new_profile(client)
    client.post(f"/api/profiles/{ana}/courses", json={"language": "en", "level": "B2"})
    q = {
        "full_sentence": "I have been.",
        "sentence": "I have ___.",
        "options": ["be", "been", "being", "was"],
        "answer": "been",
        "explanation": "x",
    }
    reading = {
        "title": "Story",
        "text": "word " * 100,
        "questions": [
            {"question": "Q?", "options": ["a", "b", "c", "d"], "answer": "a", "explanation": "y"}
        ]
        * 2,
    }
    client.app.state.llm = FakeLLM(tool_results=[{"exercises": [q] * 4}, reading])  # type: ignore[attr-defined]

    job = client.post("/api/practice/exams", json={"profile_id": ana, "language": "en"}).json()
    exam = poll_job(client, job["job_id"])["result"]
    answers = {question["id"]: "been" for question in exam["use_of_language"]}
    answers["r1"] = "a"
    graded = client.post(
        f"/api/practice/exams/{exam['exam_id']}/submit", json={"answers": answers}
    ).json()
    again = client.post(f"/api/practice/exams/{exam['exam_id']}/submit", json={"answers": answers})
    history = client.get("/api/practice/exams", params={"profile_id": ana, "language": "en"}).json()

    assert (
        "answer" not in exam["use_of_language"][0]
        and "answer" not in exam["reading"]["questions"][0]
    )
    assert exam["writing"]["mode"] == "exam" and exam["writing"]["skill"] == "exam-b2-first-writing"
    assert (graded["score"], graded["max_score"]) == (5, 6)
    assert graded["xp"]["amount"] == 60
    assert again.status_code == 409
    assert history[0]["score"] == 5


def test_parallel_requests_do_not_share_sqlite_threads(client: TestClient) -> None:
    # La web pide dashboard, categorías e historial a la vez: no debe romper SQLite.
    from concurrent.futures import ThreadPoolExecutor

    ana = new_profile(client)
    client.post(f"/api/profiles/{ana}/courses", json={"language": "en"})
    urls = [
        f"/api/profiles/{ana}/courses/en/dashboard",
        f"/api/practice/categories?profile_id={ana}&language=en",
        f"/api/practice/exams?profile_id={ana}&language=en",
    ] * 5

    with ThreadPoolExecutor(max_workers=6) as pool:
        statuses = list(pool.map(lambda url: client.get(url).status_code, urls))

    assert set(statuses) == {200}


def test_course_validation(client: TestClient) -> None:
    ana = new_profile(client)

    bad_language = client.post(f"/api/profiles/{ana}/courses", json={"language": "klingon"})
    bad_level = client.post(f"/api/profiles/{ana}/courses", json={"language": "en", "level": "Z9"})

    assert bad_language.status_code == 422 and bad_level.status_code == 422
    assert client.get(f"/api/profiles/{ana}/courses/fr/dashboard").status_code == 404
    assert client.get(f"/api/profiles/{ana}/courses/xx/dashboard").status_code == 400
