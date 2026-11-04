"""Profiles, the languages each profile is learning (courses) and their dashboard."""

from fastapi import APIRouter, status

from academia.api.deps import StoreDep
from academia.api.schemas import CourseIn, CourseOut, DashboardOut, ProfileIn, ProfileOut
from academia.languages import get_language

router = APIRouter(prefix="/api/profiles", tags=["profiles"])


@router.get("")
def list_profiles(store: StoreDep) -> list[ProfileOut]:
    return [ProfileOut.of(p, store.list_courses(p.id)) for p in store.list_profiles()]


@router.post("", status_code=status.HTTP_201_CREATED)
def create_profile(data: ProfileIn, store: StoreDep) -> ProfileOut:
    profile = store.create_profile(data.name.strip(), data.avatar, data.native_language)
    return ProfileOut.of(profile, [])


@router.get("/{profile_id}")
def get_profile(profile_id: int, store: StoreDep) -> ProfileOut:
    return ProfileOut.of(store.get_profile(profile_id), store.list_courses(profile_id))


@router.post("/{profile_id}/courses", status_code=status.HTTP_201_CREATED)
def start_course(profile_id: int, data: CourseIn, store: StoreDep) -> CourseOut:
    """Start a language (or change its CEFR level if it was already started)."""
    return CourseOut.of(store.start_course(profile_id, data.language, data.level))


@router.get("/{profile_id}/courses/{language}/dashboard")
def dashboard(profile_id: int, language: str, store: StoreDep) -> DashboardOut:
    """XP, level, streak, daily goal and achievements for the course home screen."""
    return DashboardOut.of(store.dashboard(profile_id, get_language(language).code))
