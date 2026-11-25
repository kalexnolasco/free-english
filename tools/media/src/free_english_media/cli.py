"""Plan, price and render the audio of lessons.

uv run free-english-tts content/lessons/a1/*.md                      # list the clips (dry run, free)
uv run free-english-tts content/lessons/a1/*.md --estimate           # characters and price per model
uv run free-english-tts content/lessons/a1/*.md --provider openrouter --out media-out --yes   # render (paid)
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from free_english_media.openrouter import MODEL_DEFAULT, MODELS, OpenRouterProvider, estimate, voice_id
from free_english_media.tts import DryRunProvider, plan, render


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Plan, price and render the TTS audio of lessons.")
    parser.add_argument("lessons", nargs="+", type=Path, help="lesson Markdown files")
    parser.add_argument("--provider", choices=("dry-run", "openrouter"), default="dry-run")
    parser.add_argument("--model", choices=sorted(MODELS), default=MODEL_DEFAULT)
    parser.add_argument("--accent", choices=("us", "uk"), default="us")
    parser.add_argument("--out", type=Path, default=None, help="write audio files here")
    parser.add_argument("--estimate", action="store_true", help="print characters and price, call nothing")
    parser.add_argument("--yes", action="store_true", help="confirm a paid render")
    parser.add_argument("--manifest", type=Path, default=None, help="record text -> file per accent in this JSON (the web reads it)")
    args = parser.parse_args(argv)

    voice = voice_id(args.model, args.accent)
    clips = [clip for path in args.lessons for clip in plan(path, voice=voice)]
    characters = sum(len(clip.text) for clip in clips)

    if args.estimate:
        print(f"{len(clips)} clips, {characters} characters")
        for name, spec in sorted(MODELS.items(), key=lambda item: item[1].usd_per_char):
            print(f"{name:13} {spec.id:34} {estimate(characters, name):8.4f} USD")
        return 0

    if args.provider == "openrouter":
        if args.out is None:
            parser.error("--provider openrouter needs --out")
        if not args.yes:
            parser.error(f"this render costs about {estimate(characters, args.model):.4f} USD: add --yes to confirm")
        provider = OpenRouterProvider()
    else:
        provider = DryRunProvider()

    keys = render(clips, provider, args.out)
    for key, clip in zip(keys, clips, strict=True):
        print(f"{key}\t{clip.text}")
    if args.manifest is not None and args.provider != "dry-run":
        write_manifest(args.manifest, args.accent, voice, zip(keys, clips, strict=True))
    return 0


def write_manifest(path: Path, accent: str, voice: str, rendered) -> None:
    """Merge this run into the manifest: {"voices": {accent: voice}, "clips": {accent: {text: key}}}."""
    data = json.loads(path.read_text(encoding="utf-8")) if path.is_file() else {"voices": {}, "clips": {}}
    if data["voices"].get(accent) != voice:
        data["clips"][accent] = {}  # a new voice replaces the old files
    data["voices"][accent] = voice
    for key, clip in rendered:
        data["clips"].setdefault(accent, {})[clip.text] = key
    data["clips"][accent] = dict(sorted(data["clips"][accent].items()))
    path.write_text(json.dumps(data, ensure_ascii=False, indent=1, sort_keys=True) + "\n", encoding="utf-8")


if __name__ == "__main__":
    sys.exit(main())
