# Contributing

How to work on free-english: branches, commits, checks, documentation and licences.

> **Owner:** maintainer · **Last reviewed:** 2026-12-09

## Branches

`main` is always green. Work on a short branch (`feat/<slug>`, `fix/<slug>`, `content/<level>-<slug>`) and open a
pull request into `main` (the template lists what to check). CI must pass before merging: ruff, pytest, the Astro
type check and build, and a debug build of the Android APK. Bugs, lesson mistakes and ideas go in an issue, through
its form; security problems never do (see [SECURITY.md](SECURITY.md)). Everyone follows the
[code of conduct](CODE_OF_CONDUCT.md).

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
pnpm check && pnpm build   # when you touch apps/web, packages/ui or content/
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

## Changelog and releases

A change a learner or a contributor would notice gets a line under `## [Unreleased]` in [CHANGELOG.md](CHANGELOG.md)
(Added, Changed, Fixed, Removed), in the same pull request.

There is one version for the whole app, [SemVer](https://semver.org/): `pyproject.toml`, `apps/api/pyproject.toml`,
`apps/web/package.json`, `apps/android/package.json` and `versionName` in `apps/android/android/app/build.gradle`
(`tests/test_release.py` fails if they differ). To release:

1. Raise the version in those five places, and `versionCode` by one (Android refuses an update with the same code).
2. In `CHANGELOG.md`, rename `## [Unreleased]` to `## [X.Y.Z] - YYYY-MM-DD`, add a new empty `## [Unreleased]` above
   it, and update the compare links at the bottom.
3. Commit (`:bookmark: [REL] Version X.Y.Z`), then tag and push the tag: `git tag vX.Y.Z && git push origin vX.Y.Z`.

`.github/workflows/release.yml` checks the tag against the version, runs the tests, builds the APK and publishes a
GitHub release with the APK, its SHA-256 and the CHANGELOG section. It signs the APK with the repository secrets
`ANDROID_KEYSTORE_BASE64` and `ANDROID_KEY_PASSWORD` (the same key as `apps/android/README.md`); without them it
only checks the build and publishes nothing. The maintainer then publishes the APK signed on their machine
(`bash tools/app/build.sh release`), which also creates the tag:
`gh release create vX.Y.Z apps/android/dist/free-english-X.Y.Z-release.apk --target <commit> --title "free english X.Y.Z"`.
The home page links to that file by its name, so publish it before the site.

## Licences

By contributing you agree that your code is released under the repository's code licence (`LICENSE`, MIT for now)
and your content under CC BY-SA 4.0 (`content/LICENSE`).
