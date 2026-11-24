"""Every lesson under content/ follows the lesson schema (apps/api/src/open_english_api/content.py)."""

from pathlib import Path

import pytest

from open_english_api.content import Level, lesson_files, load_lesson, load_lessons

CONTENT = Path(__file__).resolve().parents[1] / "content"


@pytest.mark.parametrize("path", lesson_files(CONTENT), ids=lambda p: str(p.relative_to(CONTENT)))
def test_lesson_is_valid(path):
    lesson = load_lesson(path)
    assert lesson.body.strip(), "the lesson has no body"


def test_ids_are_unique_and_levels_known():
    lessons = load_lessons(CONTENT)
    assert lessons, "no lessons found"
    assert {lesson.level for lesson in lessons} <= set(Level)


def test_the_a1_greetings_sample_exists():
    lesson = load_lesson(CONTENT / "lessons" / "a1" / "greetings.md")
    assert lesson.id == "a1-greetings"
    assert lesson.level is Level.A1
    assert len(lesson.exercises) >= 3


def test_content_is_cc_by_sa():
    assert "CC-BY-SA-4.0" in (CONTENT / "LICENSE").read_text(encoding="utf-8")
