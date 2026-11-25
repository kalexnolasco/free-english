"""Plan and render the audio clips of a lesson.

The pipeline is provider-neutral: `plan()` turns a lesson into clips (one per vocabulary term and example), each
with a stable key in the object store, and `render()` hands them to a `TTSProvider`. `DryRunProvider` writes nothing
and calls nothing (tests, CI). The real provider is OpenRouter (`openrouter.py`), chosen by the maintainer to keep
audio cheap; it only runs when asked for explicitly on the command line.
"""

from __future__ import annotations

import hashlib
import re
from collections.abc import Iterable
from dataclasses import dataclass
from pathlib import Path
from typing import Protocol

import yaml

VOICE_DEFAULT = "en-default"


@dataclass(frozen=True, slots=True)
class Clip:
    lesson_id: str
    text: str
    voice: str

    @property
    def key(self) -> str:
        """Object-store key: content-addressed, so a changed text gets a new file and caches stay valid."""
        digest = hashlib.sha256(f"{self.voice}\n{self.text}".encode()).hexdigest()[:16]
        slug = re.sub(r"[^a-z0-9]+", "-", self.text.lower()).strip("-")[:40] or "clip"
        return f"audio/{self.lesson_id}/{slug}-{digest}.mp3"


class TTSProvider(Protocol):
    name: str

    def synthesize(self, text: str, *, voice: str) -> bytes: ...


class DryRunProvider:
    """Synthesizes nothing: for planning, tests and CI."""

    name = "dry-run"

    def synthesize(self, text: str, *, voice: str) -> bytes:
        return b""


def read_frontmatter(path: Path) -> dict:
    text = path.read_text(encoding="utf-8")
    if not text.startswith("---\n"):
        raise ValueError(f"{path}: missing YAML frontmatter")
    meta = yaml.safe_load(text.split("---\n", 2)[1])
    if not isinstance(meta, dict) or "id" not in meta:
        raise ValueError(f"{path}: frontmatter needs an id")
    return meta


def plan(lesson_path: Path, *, voice: str = VOICE_DEFAULT) -> list[Clip]:
    """Every distinct text in the lesson's vocabulary (term and example), in order."""
    meta = read_frontmatter(lesson_path)
    texts: list[str] = []
    for item in meta.get("vocabulary") or []:
        for text in (item.get("term"), item.get("example")):
            if text and text not in texts:
                texts.append(text)
    return [Clip(lesson_id=meta["id"], text=text, voice=voice) for text in texts]


def render(clips: Iterable[Clip], provider: TTSProvider, out_dir: Path | None) -> list[str]:
    """Synthesize each clip; write it under `out_dir` when given. Returns the keys."""
    keys = []
    for clip in clips:
        if out_dir is not None and (out_dir / clip.key).is_file():
            keys.append(clip.key)  # already rendered: content-addressed keys mean it is identical
            continue
        audio = provider.synthesize(clip.text, voice=clip.voice)
        if out_dir is not None and audio:
            target = out_dir / clip.key
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(audio)
        keys.append(clip.key)
    return keys
