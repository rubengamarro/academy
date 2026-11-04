"""Shapes of the JSON the API receives and returns (Pydantic models).

Pydantic valida lo que llega (tipos, longitudes, valores permitidos) y
FastAPI responde con un error 422 si algo no cuadra, sin escribir ifs.
"""

from datetime import datetime

from pydantic import BaseModel, Field, field_validator

from academia.agents.conversation import CEFR_LEVELS
from academia.game_store import AchievementStatus, Course, Dashboard, Profile, XpGain
from academia.languages import Language, get_language


class LanguageOut(BaseModel):
    code: str
    name: str
    native_name: str
    label: str
    flag: str
    mascot: str
    mascot_name: str
    exam_skills: list[str]

    @classmethod
    def of(cls, language: Language) -> "LanguageOut":
        return cls(
            code=language.code,
            name=language.name,
            native_name=language.native_name,
            label=language.label,
            flag=language.flag,
            mascot=language.mascot,
            mascot_name=language.mascot_name,
            exam_skills=list(language.exam_skills),
        )


class ProfileIn(BaseModel):
    name: str = Field(min_length=1, max_length=30)
    avatar: str = Field(min_length=1, max_length=30)
    native_language: str = "Spanish"


class CourseIn(BaseModel):
    language: str
    level: str = "B1"

    @field_validator("language")
    @classmethod
    def known_language(cls, value: str) -> str:
        return get_language(value).code  # ValueError -> 422; "English" -> "en"

    @field_validator("level")
    @classmethod
    def known_level(cls, value: str) -> str:
        if value not in CEFR_LEVELS:
            raise ValueError(f"Level must be one of {', '.join(CEFR_LEVELS)}")
        return value


class CourseOut(BaseModel):
    language: str
    level: str
    started_at: datetime

    @classmethod
    def of(cls, course: Course) -> "CourseOut":
        return cls(language=course.language, level=course.level, started_at=course.started_at)


class ProfileOut(BaseModel):
    id: int
    name: str
    avatar: str
    native_language: str
    daily_goal_xp: int
    created_at: datetime
    courses: list[CourseOut]

    @classmethod
    def of(cls, profile: Profile, courses: list[Course]) -> "ProfileOut":
        return cls(
            id=profile.id,
            name=profile.name,
            avatar=profile.avatar,
            native_language=profile.native_language,
            daily_goal_xp=profile.daily_goal_xp,
            created_at=profile.created_at,
            courses=[CourseOut.of(course) for course in courses],
        )


class LevelOut(BaseModel):
    level: int
    xp_into_level: int
    xp_for_next: int
    progress: float


class AchievementOut(BaseModel):
    code: str
    title: str
    description: str
    icon: str
    unlocked_at: datetime | None

    @classmethod
    def of(cls, status: AchievementStatus) -> "AchievementOut":
        a = status.achievement
        return cls(
            code=a.code,
            title=a.title,
            description=a.description,
            icon=a.icon,
            unlocked_at=status.unlocked_at,
        )


class XpGainOut(BaseModel):
    """What the web needs to celebrate: XP, level-ups and new achievements."""

    amount: int
    course_xp: int
    leveled_up: bool
    level_after: int
    new_achievements: list[AchievementOut]

    @classmethod
    def of(cls, gain: XpGain) -> "XpGainOut":
        now = datetime.now()
        return cls(
            amount=gain.amount,
            course_xp=gain.course_xp,
            leveled_up=gain.leveled_up,
            level_after=gain.level_after,
            new_achievements=[
                AchievementOut.of(AchievementStatus(a, now)) for a in gain.new_achievements
            ],
        )


class DashboardOut(BaseModel):
    profile_name: str
    language: LanguageOut
    cefr_level: str
    xp: int
    level: LevelOut
    today_xp: int
    daily_goal_xp: int
    streak: int
    longest_streak: int
    achievements: list[AchievementOut]

    @classmethod
    def of(cls, dashboard: Dashboard) -> "DashboardOut":
        level = dashboard.level
        return cls(
            profile_name=dashboard.profile.name,
            language=LanguageOut.of(get_language(dashboard.course.language)),
            cefr_level=dashboard.course.level,
            xp=dashboard.course_xp,
            level=LevelOut(
                level=level.level,
                xp_into_level=level.xp_into_level,
                xp_for_next=level.xp_for_next,
                progress=level.progress,
            ),
            today_xp=dashboard.today_xp,
            daily_goal_xp=dashboard.profile.daily_goal_xp,
            streak=dashboard.streak,
            longest_streak=dashboard.longest_streak,
            achievements=[AchievementOut.of(a) for a in dashboard.achievements],
        )
