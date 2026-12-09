# AGENTS.md · free-english

> **Owner:** maintainer · **Last reviewed:** 2026-12-09

Only what the code does not tell you. The map is [ARCHITECTURE.md](ARCHITECTURE.md); the workflow,
[CONTRIBUTING.md](CONTRIBUTING.md). There is no `CLAUDE.md`: Claude Code reads this file.

## Setup and tests

- Python: `uv sync` at the root installs every workspace member (api, srs, media, infra) into one `.venv`, Python 3.12+.
- Lint: `uv run ruff check` and `uv run ruff format --check`. Ruff is pinned in the root `pyproject.toml`; its rules
  are in `.ruff.toml` (a strict rule set). Do not loosen a rule to make a change pass.
- Tests: `uv run pytest` from the root runs every suite (`pytest.ini` lists them). Tests touch no network, database or
  paid service; anything that would is marked `integration`.
- Front end: `pnpm install`, `pnpm check` (types), `pnpm build` (pnpm workspace: `apps/web`, `packages/ui`,
  `apps/android`). The APK: `bash tools/app/build.sh debug` (needs Java 21 and the Android SDK).
- Hooks, once per clone: `git config core.hooksPath .githooks`.

## Conventions

- One lesson = one Markdown file in `content/lessons/<level>/`; its `id` starts with the level (`a1-…`). The lesson
  schema is Pydantic (`apps/api/.../content.py`); the web reads lessons only from the API, and its TypeScript types for
  the API's answers are in `apps/web/src/scripts/course.ts`: change both. Every lesson is also listed in
  `content/curriculum.json`.
- Content is CC BY-SA 4.0: never paste text, audio or images you do not have the right to relicense that way.
- Typed Python everywhere; dataclasses or Pydantic models, no bare dicts across module boundaries.
- All times are UTC and timezone-aware (`packages/srs` refuses naive datetimes).
- English for code, comments, docs and commits. One README, in English.
- A user-visible change adds a line under `## [Unreleased]` in `CHANGELOG.md`. The version lives in five files
  (CONTRIBUTING.md, Changelog and releases); never bump one alone.
- A new or changed lesson also updates `content/course-graph.json` (requires, teaches, uses) and
  `content/references.json` (CEFR and Core Inventory, summarised in Spanish, never quoted at length); then
  `uv run python tools/slides/build.py`. Mark anything a source puts above the lesson's level.
- Videos: always the standard in `docs/agents/free-english-video/SKILL.md` (skill `free-english-video`, linked
  through `.claude/skills -> ../docs/agents`), starting from `videos/plantilla`. HyperFrames telemetry stays off;
  `watch` runs with the local engine only.

## Never without asking

- No secrets in files, argv or output: they live in environment variables or `0600` files outside the repo.
  `.githooks/pre-commit` blocks keys and known token shapes; never `--no-verify`.
- No paid API calls (TTS, speech, LLM) from tests or CI: providers sit behind interfaces with free stubs. Paid
  audio and video go through OpenRouter, only from the command line with `--yes`; the key stays outside the repo.
- No HeyGen sign-in, generation or credits, and no HyperFrames `publish`, `share` or cloud render.
- No `pulumi up`, no deploy, no push, no tag, no release, no new remote without the maintainer's explicit order.
- Commits: `:emoji: [TYPE] Subject in English`, short English body, only your paths
  (`git commit -m "…" -- <paths>`), no AI co-author trailer.
