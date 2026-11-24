# open-english

A free, open web app to learn English, from A1 to B2. Lessons, exercises and spaced repetition that work offline,
with a course anyone can read, improve and reuse.

> **Owner:** maintainer · **Last reviewed:** 2026-11-24

> [!NOTE]
> Early skeleton. "open-english" is a provisional name, and the code licence is provisionally MIT.

## What it is

| Piece | What it does |
|---|---|
| `apps/web` | The app: an Astro site that installs as a PWA and works without a connection |
| `apps/api` | FastAPI service for progress, spaced repetition and (later) voice |
| `content/` | The course, one Markdown file per lesson, CC BY-SA 4.0 |
| `packages/srs` | FSRS-5 spaced-repetition scheduler (Python, no dependencies) |
| `packages/ui` | Design tokens in CSS, light and dark |
| `tools/media` | Text-to-speech pipeline for lesson audio (dry run only for now) |
| `infra/` | Pulumi (Python) program, skeleton |

How they fit together: [ARCHITECTURE.md](ARCHITECTURE.md).

## Getting started

You need [uv](https://docs.astral.sh/uv/) for Python and Node 22 with [pnpm](https://pnpm.io/) for the web app.

```bash
git config core.hooksPath .githooks   # once per clone: blocks secrets in commits
uv sync                               # Python 3.12+ workspace: api, srs, media, infra
uv run ruff check && uv run ruff format --check
uv run pytest

uv run uvicorn open_english_api.main:app --reload   # API on http://127.0.0.1:8000 (docs at /docs)
uv run open-english-tts content/lessons/a1/greetings.md   # list the audio clips a lesson needs

pnpm install && pnpm dev              # web app on http://localhost:4321 (no pnpm? run `corepack enable` once)
```

A local PostgreSQL (not used by the API yet): copy `.env.example` to `.env`, set a password, then
`docker compose up -d`.

## Layout

```text
apps/api/        FastAPI app (src/open_english_api) and its tests
apps/web/        Astro app; reads ../../content/lessons
content/         lessons/<level>/<slug>.md and the content LICENSE
packages/srs/    FSRS-5 scheduler and its tests
packages/ui/     tokens.css
tools/media/     TTS planner/renderer and its tests
infra/           Pulumi.yaml, __main__.py, src/open_english_infra
tests/           repo-wide tests: every lesson validates, the secret hook works
```

## Writing a lesson

Add `content/lessons/<level>/<slug>.md` with the frontmatter described in
[ARCHITECTURE.md](ARCHITECTURE.md#the-lesson-format), then run `uv run pytest tests/test_content.py`. The A1
[greetings lesson](content/lessons/a1/greetings.md) is the model to copy.

## Contributing

See [CONTRIBUTING.md](CONTRIBUTING.md). Agents (and humans in a hurry): [AGENTS.md](AGENTS.md).

## Licence

Code: [MIT](LICENSE) (provisional). Course content under `content/`: [CC BY-SA 4.0](content/LICENSE).
