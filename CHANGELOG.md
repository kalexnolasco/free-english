# Changelog

What changes for learners and contributors in each version of free english. The format follows
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/) and the version numbers follow
[Semantic Versioning](https://semver.org/). One version for the whole app: web, API and Android.

## [Unreleased]

## [0.1.0] - not released yet

The first version: the whole course from A1 to B2, on the web and as an Android app.

### Added

- **Course:** 48 lessons, 12 per level from A1 to B2, one Markdown file each under CC BY-SA 4.0, with vocabulary,
  grammar, dialogues and exercises; the plan, the course route graph and the official sources (CEFR Companion Volume,
  British Council–EAQUALS Core Inventory, Cambridge English Profile) for every lesson.
- **Drawings:** a pictogram for every word, generated from one catalogue.
- **Audio:** recorded voices for the A1 lessons, US and UK accents.
- **Web:** an installable app (PWA) in Spanish with the kalexnolasco brand; a lesson seen once opens offline; the
  lessons come from the API, so a new lesson needs no rebuild.
- **Spaced repetition:** a review page («Repasar») that brings each word back just before it is forgotten (FSRS-5);
  it runs in the browser, with no account and no connection. The home page offers the lesson left half-way.
- **Free practice:** every lesson ends with a dictation and its phrases in pieces to put in order, as often as
  you like; a «Recursos» page links free sites to listen, read, write and speak, by level.
- **Accounts (optional, free):** sign in with GitHub, Google or an e-mail link to keep progress on every device;
  export and delete everything at any time.
- **Premium practice:** written practice with four specialised agents (chat, role-play, lesson review, corrector) and
  a coach that points out mistakes in Spanish, with plan limits, a monthly budget and a kill switch; Stripe billing.
- **Android app:** the whole course inside the APK, works with no connection; back gesture, the brand's icons, and the
  phone's own voice for the phrases with no recorded audio (with a button to install it). It sends nothing anywhere ([PRIVACY.md](PRIVACY.md))
  and has its Google Play listing ready.
- **Slides and videos:** an animated slide deck for each A1 lesson and narrated lesson videos.
- **Production:** one Hetzner server with the API, PostgreSQL, Caddy (HTTPS) and daily backups; the static site on
  GitHub Pages.
- **Project:** CI (ruff, pytest, type check, web and Android builds), a release workflow for the APK, Dependabot,
  issue templates, a secret-blocking commit hook, and this changelog.

[Unreleased]: https://github.com/kalexnolasco/free-english/compare/v0.1.0...HEAD
[0.1.0]: https://github.com/kalexnolasco/free-english/releases/tag/v0.1.0
