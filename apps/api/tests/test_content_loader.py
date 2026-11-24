from pathlib import Path

import pytest
from pydantic import ValidationError

from free_english_api.content import LessonFormatError, load_lesson, load_lessons, split_frontmatter

VALID = """---
id: a1-numbers
title: Numbers
level: A1
order: 2
summary: Count to ten.
objectives: [Count to ten.]
exercises:
  - {id: n-1, type: multiple_choice, prompt: "2 + 2?", options: [three, four], answer: four}
license: CC-BY-SA-4.0
authors: [someone]
---
# Numbers
"""


def write(tmp_path: Path, level: str, name: str, text: str) -> Path:
    path = tmp_path / "lessons" / level / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    return path


def test_loads_a_valid_lesson(tmp_path):
    lesson = load_lesson(write(tmp_path, "a1", "numbers.md", VALID))
    assert lesson.id == "a1-numbers"
    assert lesson.body == "# Numbers\n"


def test_requires_frontmatter():
    with pytest.raises(LessonFormatError):
        split_frontmatter("# no frontmatter")


@pytest.mark.parametrize(
    ("old", "new"),
    [
        ("answer: four", "answer: five"),  # answer not an option
        ("level: A1", "level: C2"),  # unknown level
        ("license: CC-BY-SA-4.0", "license: all-rights-reserved"),
        ("id: a1-numbers", "id: b1-numbers"),  # id does not match level
        ("order: 2", "order: 2\ncolour: red"),  # unknown field
    ],
)
def test_rejects_invalid_lessons(tmp_path, old, new):
    with pytest.raises(ValidationError):
        load_lesson(write(tmp_path, "a1", "numbers.md", VALID.replace(old, new)))


def test_rejects_lesson_in_wrong_level_dir(tmp_path):
    with pytest.raises(LessonFormatError):
        load_lesson(write(tmp_path, "b1", "numbers.md", VALID))


def test_rejects_duplicate_ids(tmp_path):
    write(tmp_path, "a1", "one.md", VALID)
    write(tmp_path, "a1", "two.md", VALID)
    with pytest.raises(LessonFormatError, match="duplicate"):
        load_lessons(tmp_path)
