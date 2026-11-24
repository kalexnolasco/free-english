"""`uv run free-english-tts content/lessons/a1/greetings.md` prints the clips a lesson needs (dry run)."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from free_english_media.tts import VOICE_DEFAULT, DryRunProvider, plan, render

PROVIDERS = {"dry-run": DryRunProvider}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Plan (and later render) the TTS audio of lessons.")
    parser.add_argument("lessons", nargs="+", type=Path, help="lesson Markdown files")
    parser.add_argument("--provider", choices=sorted(PROVIDERS), default="dry-run")
    parser.add_argument("--voice", default=VOICE_DEFAULT)
    parser.add_argument("--out", type=Path, default=None, help="write audio files here (ignored by the dry run)")
    args = parser.parse_args(argv)

    provider = PROVIDERS[args.provider]()
    for path in args.lessons:
        clips = plan(path, voice=args.voice)
        for key, clip in zip(render(clips, provider, args.out), clips, strict=True):
            print(f"{key}\t{clip.text}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
