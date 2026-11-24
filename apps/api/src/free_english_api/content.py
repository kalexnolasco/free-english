"""The lesson format: Markdown with a YAML frontmatter, validated by these models.

`content/lessons/<level>/<slug>.md` holds one lesson. apps/web reads the same files with an equivalent Zod schema
(apps/web/src/content.config.ts); keep both in step.
"""

from __future__ import annotations

from enum import StrEnum
from pathlib import Path
from typing import Annotated, Literal

import yaml
from pydantic import BaseModel, ConfigDict, Field, StringConstraints, model_validator

Slug = Annotated[str, StringConstraints(pattern=r"^[a-z0-9]+(-[a-z0-9]+)*$")]
Text = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1)]


class Level(StrEnum):
    A1 = "A1"
    A2 = "A2"
    B1 = "B1"
    B2 = "B2"


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


LanguageCode = Annotated[str, StringConstraints(pattern=r"^[a-z]{2}$")]


class ExamplePart(Strict):
    """One piece of an example sentence with its literal Spanish gloss (the web's exploded view)."""

    en: Text
    es: Text


class VocabularyItem(Strict):
    term: Text
    translations: dict[LanguageCode, Text] = Field(min_length=1)
    example: Text | None = None
    example_translations: dict[LanguageCode, Text] = Field(default_factory=dict)
    breakdown: list[ExamplePart] = Field(default_factory=list)
    image: Slug | None = None  # a drawing in content/pictograms/<image>.svg

    @model_validator(mode="after")
    def _breakdown_rebuilds_the_example(self) -> VocabularyItem:
        if self.breakdown and " ".join(part.en for part in self.breakdown) != self.example:
            raise ValueError(f"vocabulary {self.term!r}: the breakdown pieces do not rebuild the example")
        return self


class MultipleChoice(Strict):
    id: Slug
    type: Literal["multiple_choice"]
    prompt: Text
    options: list[Text] = Field(min_length=2)
    answer: Text

    @model_validator(mode="after")
    def _answer_is_an_option(self) -> MultipleChoice:
        if self.answer not in self.options:
            raise ValueError(f"exercise {self.id}: answer is not one of the options")
        return self


class FreeAnswer(Strict):
    id: Slug
    type: Literal["fill_in", "translate"]
    prompt: Text
    answer: Text
    accept: list[Text] = Field(default_factory=list)


Exercise = Annotated[MultipleChoice | FreeAnswer, Field(discriminator="type")]


class LessonMeta(Strict):
    id: Slug
    title: Text
    level: Level
    order: int = Field(ge=1)
    summary: Text
    objectives: list[Text] = Field(min_length=1)
    vocabulary: list[VocabularyItem] = Field(default_factory=list)
    exercises: list[Exercise] = Field(default_factory=list)
    license: Literal["CC-BY-SA-4.0"]
    authors: list[Text] = Field(min_length=1)

    @model_validator(mode="after")
    def _id_matches_level(self) -> LessonMeta:
        if not self.id.startswith(self.level.lower() + "-"):
            raise ValueError(f"lesson id {self.id!r} must start with {self.level.lower()}-")
        ids = [e.id for e in self.exercises]
        if len(ids) != len(set(ids)):
            raise ValueError(f"lesson {self.id}: duplicate exercise ids")
        return self


class LessonSummary(Strict):
    id: str
    title: str
    level: Level
    order: int
    summary: str


class Lesson(LessonMeta):
    body: str

    def summary_view(self) -> LessonSummary:
        return LessonSummary(id=self.id, title=self.title, level=self.level, order=self.order, summary=self.summary)


class LessonFormatError(ValueError):
    """A lesson file that does not follow the format."""


def split_frontmatter(text: str) -> tuple[dict, str]:
    """Split `---`-delimited YAML frontmatter from the Markdown body."""
    if not text.startswith("---\n"):
        raise LessonFormatError("missing YAML frontmatter")
    try:
        _, raw, body = text.split("---\n", 2)
    except ValueError:
        raise LessonFormatError("unterminated YAML frontmatter")
    meta = yaml.safe_load(raw)
    if not isinstance(meta, dict):
        raise LessonFormatError("frontmatter is not a mapping")
    return meta, body.lstrip("\n")


def load_lesson(path: Path) -> Lesson:
    meta, body = split_frontmatter(path.read_text(encoding="utf-8"))
    lesson = Lesson.model_validate({**meta, "body": body})
    pictograms = path.parents[2] / "pictograms"
    for item in lesson.vocabulary:
        if item.image and not (pictograms / f"{item.image}.svg").is_file():
            raise LessonFormatError(f"{path}: {item.term!r} uses a pictogram that does not exist: {item.image}")
    if path.parent.name != lesson.level.lower():
        raise LessonFormatError(f"{path}: a {lesson.level} lesson must live in lessons/{lesson.level.lower()}/")
    return lesson


def lesson_files(content_dir: Path) -> list[Path]:
    return sorted((content_dir / "lessons").glob("*/*.md"))


def load_lessons(content_dir: Path) -> list[Lesson]:
    """Every lesson, ordered by level then order. Raises on any invalid file or duplicate id."""
    lessons = [load_lesson(p) for p in lesson_files(content_dir)]
    seen: set[str] = set()
    for lesson in lessons:
        if lesson.id in seen:
            raise LessonFormatError(f"duplicate lesson id {lesson.id}")
        seen.add(lesson.id)
    return sorted(lessons, key=lambda lesson: (list(Level).index(lesson.level), lesson.order))
