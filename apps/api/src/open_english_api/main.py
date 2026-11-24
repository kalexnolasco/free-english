"""The FastAPI application: `uv run uvicorn open_english_api.main:app --reload`."""

from __future__ import annotations

from datetime import UTC, datetime
from functools import lru_cache

from fastapi import Depends, FastAPI, HTTPException
from pydantic import BaseModel, Field

from open_english_api import __version__
from open_english_api.content import Lesson, LessonSummary, Level, load_lessons
from open_english_api.settings import Settings
from open_english_srs import Card, Rating, Scheduler

app = FastAPI(title="open-english API", version=__version__)


@lru_cache
def get_settings() -> Settings:
    return Settings.from_env()


def get_lessons(settings: Settings = Depends(get_settings)) -> list[Lesson]:
    return load_lessons(settings.content_dir)


def get_scheduler() -> Scheduler:
    return Scheduler()


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok", "version": __version__}


@app.get("/lessons")
def list_lessons(level: Level | None = None, lessons: list[Lesson] = Depends(get_lessons)) -> list[LessonSummary]:
    return [lesson.summary_view() for lesson in lessons if level is None or lesson.level == level]


@app.get("/lessons/{lesson_id}")
def get_lesson(lesson_id: str, lessons: list[Lesson] = Depends(get_lessons)) -> Lesson:
    for lesson in lessons:
        if lesson.id == lesson_id:
            return lesson
    raise HTTPException(status_code=404, detail="lesson not found")


class CardState(BaseModel):
    stability: float | None = Field(default=None, gt=0)
    difficulty: float | None = Field(default=None, ge=1, le=10)
    due: datetime | None = None
    last_review: datetime | None = None
    reps: int = Field(default=0, ge=0)
    lapses: int = Field(default=0, ge=0)


class ReviewRequest(BaseModel):
    card: CardState = Field(default_factory=CardState)
    rating: Rating
    reviewed_at: datetime | None = None


@app.post("/reviews/schedule")
def schedule_review(request: ReviewRequest, scheduler: Scheduler = Depends(get_scheduler)) -> CardState:
    """Stateless for now: the client sends the card's state and gets the next one. Persistence comes with PostgreSQL."""
    now = request.reviewed_at or datetime.now(UTC)
    if now.tzinfo is None:
        raise HTTPException(status_code=422, detail="reviewed_at must carry a timezone")
    card = scheduler.review(Card(**request.card.model_dump()), request.rating, now)
    return CardState(**{name: getattr(card, name) for name in CardState.model_fields})
