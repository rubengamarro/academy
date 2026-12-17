"""Exams and exercises: grammar practice about weak points, and mock exams by level."""

import json
import random
from typing import Any

from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel, Field

from academia.agents.conversation import CEFR_LEVELS
from academia.agents.grammar import GrammarAgent
from academia.agents.mock_exam import MockExamAgent
from academia.api.deps import LlmDep, SettingsDep, StoreDep
from academia.api.jobs import JobManager, Report
from academia.api.schemas import XpGainOut
from academia.db import Database, GrammarAttempt
from academia.languages import Language, get_language
from academia.rubric import load_tasks
from academia.taxonomy import load_error_taxonomy

router = APIRouter(prefix="/api/practice", tags=["practice"])

# Temas de writing para los idiomas sin examen oficial (se corrigen en modo libre).
FREE_WRITING_TASKS = [
    (
        "Tu ciudad",
        "Describe your town or city: what can people do there and what would you change?",
    ),
    ("Un día perfecto", "Describe your perfect day from morning to night."),
    ("Un recuerdo", "Write about a happy memory from your childhood."),
]


def _jobs(request: Request) -> JobManager:
    return request.app.state.jobs


# --- Gramática ---------------------------------------------------------------------


class GrammarIn(BaseModel):
    profile_id: int
    language: str
    category: str | None = None
    count: int = Field(default=5, ge=3, le=10)


class AnswerIn(BaseModel):
    sentence: str
    correct_answer: str
    given_answer: str
    is_correct: bool


class GrammarResultsIn(BaseModel):
    profile_id: int
    language: str
    category: str
    answers: list[AnswerIn] = Field(min_length=1, max_length=20)


@router.get("/categories")
def categories(
    profile_id: int, language: str, store: StoreDep, settings: SettingsDep
) -> dict[str, Any]:
    """Every grammar category with the student's mistakes and scores (their weak points)."""
    lang = get_language(language)
    store.get_profile(profile_id)
    taxonomy = load_error_taxonomy()
    with Database(settings.db_path) as db:
        errors = db.error_counts(lang.name, profile_id)
        stats = db.grammar_stats(lang.name, profile_id)
        weakest = db.weakest_category(lang.name, profile_id=profile_id)
    return {
        "recommended": weakest,
        "categories": [
            {
                "code": c.code,
                "label": c.label,
                "description": c.description,
                "examples": list(c.examples),
                "errors": errors.get(c.code, 0),
                "correct": stats.get(c.code, (0, 0))[0],
                "total": stats.get(c.code, (0, 0))[1],
            }
            for c in taxonomy.categories
            if c.code != "other"
        ],
    }


@router.post("/grammar")
def grammar(
    data: GrammarIn, request: Request, store: StoreDep, settings: SettingsDep, llm: LlmDep
) -> dict[str, str]:
    """Start a job that creates exercises about one category (the weakest if none is given)."""
    lang = get_language(data.language)
    profile = store.get_profile(data.profile_id)
    course = store.get_course(profile.id, lang.code)
    taxonomy = load_error_taxonomy()
    if data.category and data.category not in taxonomy.codes:
        raise HTTPException(400, f"Unknown category {data.category!r}")

    def task(report: Report) -> dict[str, Any]:
        with Database(settings.db_path) as db:
            category = (
                data.category
                or db.weakest_category(lang.name, profile_id=profile.id)
                or "verb_tense"
            )
            mistakes = db.recent_errors(lang.name, category, profile_id=profile.id)
        report(0.2, f"Preparando ejercicios de «{taxonomy.labels.get(category, category)}»...")
        agent = GrammarAgent(
            llm,
            language=lang.name,
            level=course.level,
            native_language=profile.native_language,
            taxonomy=taxonomy,
        )
        exercises = agent.create_exercises(category, data.count, mistakes)
        report(0.95, "Barajando las opciones...")  # si lo cancelaron, aquí se detiene
        return {
            "category": category,
            "label": taxonomy.labels.get(category, category),
            "based_on_your_mistakes": len(mistakes),
            "exercises": [
                {
                    "sentence": e.sentence,
                    "options": list(e.options),
                    "answer": e.answer,
                    "explanation": e.explanation,
                }
                for e in exercises
            ],
        }

    return {"job_id": _jobs(request).submit(task).id}


@router.post("/grammar/results")
def grammar_results(data: GrammarResultsIn, store: StoreDep, settings: SettingsDep) -> XpGainOut:
    """Save a finished round of exercises and give XP (10 per hit, 2 per try)."""
    lang = get_language(data.language)
    profile = store.get_profile(data.profile_id)
    course = store.get_course(profile.id, lang.code)
    attempts = [
        GrammarAttempt(
            lang.name,
            course.level,
            data.category,
            a.sentence,
            a.correct_answer,
            a.given_answer,
            a.is_correct,
        )
        for a in data.answers
    ]
    store.db.save_grammar_attempts(attempts, profile.id)
    hits = sum(a.is_correct for a in data.answers)
    gain = store.add_xp(
        profile.id, lang.code, "grammar_round", amount=hits * 10 + len(data.answers) * 2
    )
    return XpGainOut.of(gain)


# --- Simulacros --------------------------------------------------------------------


class MockExamIn(BaseModel):
    profile_id: int
    language: str
    level: str | None = None


class SubmitIn(BaseModel):
    answers: dict[str, str]


def _writing_task(language: Language, level: str) -> dict[str, Any]:
    """Pick the writing part: an official rubric task in English, a free task otherwise."""
    if language.exam_skills:
        skill = "exam-c1-advanced-writing" if level in ("C1", "C2") else "exam-b2-first-writing"
        if skill in language.exam_skills:
            task = random.choice(load_tasks(skill))
            return {"mode": "exam", "skill": skill, "title": task.title, "prompt": task.prompt}
    title, prompt = random.choice(FREE_WRITING_TASKS)
    return {"mode": "free", "skill": None, "title": title, "prompt": prompt}


def _public(exam_id: int, level: str, content: dict[str, Any]) -> dict[str, Any]:
    """The exam without answers or explanations: that's what the browser gets."""

    def strip(question: dict[str, Any]) -> dict[str, Any]:
        return {k: v for k, v in question.items() if k not in ("answer", "explanation")}

    return {
        "exam_id": exam_id,
        "level": level,
        "use_of_language": [strip(q) for q in content["use_of_language"]],
        "reading": {
            **content["reading"],
            "questions": [strip(q) for q in content["reading"]["questions"]],
        },
        "writing": content["writing"],
    }


@router.post("/exams")
def create_exam(
    data: MockExamIn, request: Request, store: StoreDep, settings: SettingsDep, llm: LlmDep
) -> dict[str, str]:
    """Start a job that writes a mock exam (two calls to the model: a few minutes on CPU)."""
    lang = get_language(data.language)
    profile = store.get_profile(data.profile_id)
    course = store.get_course(profile.id, lang.code)
    level = data.level or course.level
    if level not in CEFR_LEVELS:
        raise HTTPException(400, f"Unknown level {level!r}")
    agent = MockExamAgent(
        llm, language=lang.name, level=level, native_language=profile.native_language
    )

    def task(report: Report) -> dict[str, Any]:
        report(0.1, "Redactando la parte de gramática y vocabulario...")
        questions = agent.use_of_language()
        report(0.55, "Escribiendo el texto de comprensión lectora...")
        reading = agent.reading()
        report(0.95, "Grapando las hojas del examen...")
        content = {
            "use_of_language": [
                {
                    "id": f"u{i}",
                    "sentence": q.sentence,
                    "options": list(q.options),
                    "answer": q.answer,
                    "explanation": q.explanation,
                }
                for i, q in enumerate(questions, start=1)
            ],
            "reading": {
                "title": reading.title,
                "text": reading.text,
                "questions": [
                    {
                        "id": f"r{i}",
                        "question": q.question,
                        "options": list(q.options),
                        "answer": q.answer,
                        "explanation": q.explanation,
                    }
                    for i, q in enumerate(reading.questions, start=1)
                ],
            },
            "writing": _writing_task(lang, level),
        }
        with Database(settings.db_path) as db:
            exam_id = db.save_mock_exam(profile.id, lang.name, level, content)
        return _public(exam_id, level, content)

    return {"job_id": _jobs(request).submit(task).id}


@router.post("/exams/{exam_id}/submit")
def submit_exam(exam_id: int, data: SubmitIn, store: StoreDep) -> dict[str, Any]:
    """Grade the answers here, in the server: the browser never had the solutions."""
    row = store.db.get_mock_exam(exam_id)
    if row is None:
        raise HTTPException(404, "Unknown exam")
    if row["submitted_at"]:
        raise HTTPException(409, "This exam was already submitted")
    content = json.loads(row["content_json"])
    questions = content["use_of_language"] + content["reading"]["questions"]
    results = []
    for question in questions:
        given = data.answers.get(question["id"], "")
        results.append(
            {
                "id": question["id"],
                "given": given,
                "answer": question["answer"],
                "correct": given == question["answer"],
                "explanation": question["explanation"],
            }
        )
    score = sum(r["correct"] for r in results)
    store.db.submit_mock_exam(exam_id, score, len(results))
    gain = store.add_xp(row["profile_id"], get_language(row["language"]).code, "exam_completed")
    return {
        "score": score,
        "max_score": len(results),
        "results": results,
        "xp": XpGainOut.of(gain).model_dump(mode="json"),
    }


@router.get("/exams")
def exam_history(profile_id: int, language: str, store: StoreDep) -> list[dict[str, Any]]:
    rows = store.db.mock_exam_history(profile_id, get_language(language).name)
    return [dict(row) for row in rows]
