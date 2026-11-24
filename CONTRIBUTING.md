# Contributing

How to work on free-english: branches, commits, checks, documentation and licences.

> **Owner:** maintainer · **Last reviewed:** 2026-11-24

## Branches

`main` is always green. Work on a short branch (`feat/<slug>`, `fix/<slug>`, `content/<level>-<slug>`) and open a
pull request into `main`. CI (ruff, pytest, the Astro build) must pass before merging.

## Commits

```text
:emoji_code: [TYPE] Subject in the imperative, in English

A short body, in English, optional: why, not what.
```

- **TYPE**, one of: `ADD UPD FIX DEL NEW DOC FEAT REF STYLE TEST CI BUILD PERF HOTFIX REL MERGE`. The most used:
  `:sparkles: [ADD]`, `:bug: [FIX]`, `:memo: [DOC]`, `:recycle: [UPD]`, `:fire: [DEL]`, `:tada: [ADD]` (a start).
- **Only your files**: `git commit -m "…" -- <path1> <path2>`. Never `git add -A` or `commit -a`.
- No AI co-author trailer.

## Before every commit

```bash
uv run ruff check
uv run ruff format --check
uv run pytest
pnpm build            # when you touch apps/web, packages/ui or content/
```

## Secrets

Nothing secret enters the repo: not in a file, not in a command line, not in test output. `.gitignore` refuses
key-shaped files and `.env`; `.githooks/pre-commit` refuses private keys, WireGuard keys, webhook signatures and known
token prefixes (GitHub, GitLab, Slack, OpenAI/Anthropic `sk-`, AWS, Google, Pulumi). Enable it once per clone:

```bash
git config core.hooksPath .githooks
```

If it stops a false positive, rewrite the value so it does not look like a secret (tests build fake ones at runtime).

## Content

- One lesson per file, `content/lessons/<level>/<slug>.md`; `uv run pytest tests/test_content.py` validates it.
- Write original material, or material you may publish under CC BY-SA 4.0, and add yourself to `authors`.
- Keep lessons short: a few objectives, a handful of vocabulary items, at least three exercises.

## Documentation

Every page carries `> **Owner:** <role> · **Last reviewed:** YYYY-MM-DD` under its lead. A change updates the pages it
makes untrue in the same pull request: the README when usage changes, ARCHITECTURE.md when a piece or a flow changes.

## Licences

By contributing you agree that your code is released under the repository's code licence (`LICENSE`, MIT for now)
and your content under CC BY-SA 4.0 (`content/LICENSE`).
