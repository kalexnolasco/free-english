"""The course as the web app reads it: the plan, each lesson ready to show, its audio and its drawings.

Everything comes from content/ at runtime, so a new or edited lesson is live as soon as the file is on the server;
the web app is never rebuilt for it. Files are re-read only when one of them changes.
"""

from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException, Response
from markdown_it import MarkdownIt
from pydantic import BaseModel

from free_english_api.content import Lesson, LessonSummary, Level, Slug, lesson_files, load_lessons
from free_english_api.settings import Settings, get_settings

router = APIRouter()

# Lesson bodies are trusted Markdown from the repo, rendered without raw HTML all the same.
_markdown = MarkdownIt("commonmark", {"html": False}).enable("table")
CACHE = "public, max-age=300"


def _stamp(paths: list[Path]) -> tuple[tuple[str, int], ...]:
    return tuple((str(p), p.stat().st_mtime_ns) for p in paths if p.exists())


@lru_cache(maxsize=4)
def _lessons(content_dir: Path, stamp: tuple) -> list[Lesson]:
    return load_lessons(content_dir)


def get_lessons(settings: Settings = Depends(get_settings)) -> list[Lesson]:
    """Every lesson, parsed once and again only after a file is added, removed or edited."""
    return _lessons(settings.content_dir, _stamp(lesson_files(settings.content_dir)))


@lru_cache(maxsize=16)
def _json(path: Path, stamp: tuple) -> dict | list:
    return json.loads(path.read_text(encoding="utf-8"))


def read_json(path: Path, default: dict | list) -> dict | list:
    return _json(path, _stamp([path])) if path.is_file() else default


class CurriculumEntry(BaseModel):
    id: str
    month: int
    month_title: str
    title: str
    title_es: str
    lesson: str | None = None
    level: Level | None = None
    written: bool = False


class LessonPage(Lesson):
    """A lesson with what the page needs: the notes as HTML, the recorded clips of its texts and the next lesson."""

    body_html: str
    audio: dict[str, dict[str, str]]
    next: LessonSummary | None = None


@router.get("/curriculum")
def curriculum(response: Response, settings: Settings = Depends(get_settings), lessons: list[Lesson] = Depends(get_lessons)) -> list[CurriculumEntry]:
    """The planned course in order; `written` says which entries already have a lesson."""
    response.headers["Cache-Control"] = CACHE
    levels = {lesson.id: lesson.level for lesson in lessons}
    entries = read_json(settings.content_dir / "curriculum.json", [])
    return sorted(
        (CurriculumEntry(**entry, level=levels.get(entry.get("lesson")), written=entry.get("lesson") in levels) for entry in entries),
        key=lambda entry: entry.id,
    )


@router.get("/lessons")
def list_lessons(response: Response, level: Level | None = None, lessons: list[Lesson] = Depends(get_lessons)) -> list[LessonSummary]:
    response.headers["Cache-Control"] = CACHE
    return [lesson.summary_view() for lesson in lessons if level is None or lesson.level == level]


@router.get("/lessons/{lesson_id}")
def get_lesson(lesson_id: str, response: Response, settings: Settings = Depends(get_settings), lessons: list[Lesson] = Depends(get_lessons)) -> LessonPage:
    index = next((i for i, lesson in enumerate(lessons) if lesson.id == lesson_id), None)
    if index is None:
        raise HTTPException(status_code=404, detail="lesson not found")
    lesson = lessons[index]
    clips = read_json(settings.content_dir / "audio.json", {}).get("clips", {})
    texts = {text for item in lesson.vocabulary for text in (item.term, item.example) if text}
    audio = {accent: {text: path for text, path in files.items() if text in texts} for accent, files in clips.items()}
    following = lessons[index + 1].summary_view() if index + 1 < len(lessons) else None
    response.headers["Cache-Control"] = CACHE
    return LessonPage(**lesson.model_dump(), body_html=_markdown.render(lesson.body), audio=audio, next=following)


@router.get("/pictograms")
def pictograms(response: Response, settings: Settings = Depends(get_settings)) -> dict[str, dict[str, str]]:
    """The drawing catalogue: slug → English word, Spanish word and group."""
    response.headers["Cache-Control"] = CACHE
    return read_json(settings.content_dir / "pictograms" / "index.json", {})


@router.get("/pictograms/{name}.svg")
def pictogram(name: Slug, settings: Settings = Depends(get_settings)) -> Response:
    path = settings.content_dir / "pictograms" / f"{name}.svg"
    if not path.is_file():
        raise HTTPException(status_code=404, detail="pictogram not found")
    return Response(path.read_bytes(), media_type="image/svg+xml", headers={"Cache-Control": "public, max-age=86400"})
