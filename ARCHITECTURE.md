# Architecture

How free-english fits together: the pieces of the monorepo, what each one owns and depends on, and how a lesson
travels from a Markdown file to a learner's phone. For whoever needs the whole picture before touching one part.

> **Owner:** maintainer · **Last reviewed:** 2026-12-10

## Context and scope

free-english is a free, open web app to learn English from A1 to B2. It is one monorepo: a static web app (Astro, a
PWA), a small API (FastAPI) that serves the course and keeps what must live on a server (accounts, progress, spaced
repetition, voice), and
the course itself as plain Markdown files that anyone can read, fix and reuse under CC BY-SA 4.0. The code is MIT for
now (see [Pending decisions](#pending-decisions)).

The web app is a shell: the course (plan, lessons, drawings) comes from the API, so a lesson written or fixed on the
server is live at once, with no rebuild of the site (decided 2026-12-03). The service worker keeps the last answer
of each course request, so a lesson opened once still opens without a connection; a lesson never opened needs one.

## Parts

```mermaid
flowchart LR
    L(["Learner<br/>phone or desktop"])
    subgraph REPO["monorepo"]
        WEB["apps/web<br/>Astro + PWA, offline<br/>lessons, exercises, review"]
        API["apps/api<br/>FastAPI · Python 3.12 · uv<br/>progress, review, voice"]
        CONTENT["content/<br/>lessons A1→B2<br/>Markdown + YAML · CC BY-SA"]
        SRS["packages/srs<br/>FSRS-5 scheduler"]
        UI["packages/ui<br/>CSS tokens, light and dark"]
        MEDIA["tools/media<br/>text → audio (TTS)"]
        INFRA["infra/<br/>Pulumi (Python)"]
    end
    DB[("PostgreSQL<br/>learners and progress")]
    STORE[("Object store<br/>audio and video<br/>S3 or R2")]
    AI["Voice and AI<br/>Whisper: pronunciation<br/>Claude: conversation"]
    CI["GitHub Actions<br/>ruff, pytest, build"]

    L -->|"uses"| WEB
    WEB -->|"HTTPS / JSON"| API
    CONTENT -->|"read at runtime"| API
    UI --> WEB
    SRS --> API
    API -->|"SQL"| DB
    API -.->|"interfaces only, for now"| AI
    CONTENT --> MEDIA
    MEDIA -.->|"uploads clips"| STORE
    STORE -->|"serves audio"| WEB
    INFRA -.->|"provisions"| DB & STORE
    CI -.->|"checks"| REPO

    class API,WEB core;
    class CONTENT,SRS,UI,MEDIA,INFRA part;
    class DB,STORE store;
    class L,AI,CI ext;
    classDef default fill:#f6f8fa,stroke:#d0d7de,color:#1f2328;
    classDef core  fill:#017a96,stroke:#017a96,color:#ffffff;
    classDef part  fill:#f6f8fa,stroke:#d0d7de,color:#1f2328;
    classDef store fill:#eaeef2,stroke:#59636e,color:#1f2328;
    classDef ext   fill:#ffffff,stroke:#59636e,color:#59636e,stroke-dasharray:4 3;
```

Dashed arrows are planned: the code has the interface or the skeleton, not the live connection. The original
sketch is [docs/architecture-draft.svg](docs/architecture-draft.svg).

| Part | Responsibility | Stack | Code |
|---|---|---|---|
| `apps/web` | The learner's app: fetches the plan and each lesson from the API, renders the bench and the exercises, checks answers in the browser, keeps what it has seen for offline use (service worker). Built as static files. | Astro 5, TypeScript | `apps/web/` |
| `apps/android` | The Android app (decided 2026-12-06): the same web wrapped by Capacitor, built with `PUBLIC_COURSE_URL=/curso` so it reads a snapshot of the course answers shipped inside the APK (`tools/app/snapshot.py`, made from the API's own router). No connection needed; accounts and premium practice need the API. | Capacitor 8, Android SDK 36, Java 21 | `apps/android/`, `tools/app/` |
| `apps/api` | The server side: `/health`, the course (`/curriculum`, `/lessons`, `/lessons/{id}` with the notes as HTML and the lesson's audio, `/pictograms`), the review scheduler (`/reviews/schedule`), the optional accounts (`/auth/*`, `/me`, `/me/progress`) and the voice/AI interfaces. | FastAPI, Pydantic 2, SQLAlchemy 2, Python ≥ 3.12, uv, ruff | `apps/api/` |
| PostgreSQL | Learners, their logins, sessions and progress (review cards next). Local: `compose.yaml`. | PostgreSQL 17 | `compose.yaml` |
| `content/` | The course: one Markdown file per lesson with YAML frontmatter (id, level, objectives, vocabulary, exercises, licence). The single source for web, API and media. | Markdown, YAML | `content/lessons/<level>/` |
| `packages/srs` | Spaced repetition: a dependency-free FSRS-5 scheduler (rating → new stability, difficulty and due date). | Python | `packages/srs/` |
| `packages/ui` | Design tokens as CSS custom properties, light and dark (system preference or `data-theme`). | CSS | `packages/ui/tokens.css` |
| `tools/media` | Plans the audio clips of each lesson (terms and examples) with content-addressed keys and renders them through a `TTSProvider`. Dry run by default; OpenRouter for real audio. | Python | `tools/media/` |
| Object store | Audio and video, served to the web app. S3 or Cloudflare R2 (pending). | — | `infra/` |
| Agents | Premium written practice with specialised agents (LangGraph), under plan limits and a monthly budget; see [Premium practice](#premium-practice-agents-and-governance). | LangGraph, LangChain, OpenRouter, Stripe | `apps/api/src/free_english_api/agents/`, `governance.py`, `billing.py` |
| Voice | Speech recognition to score pronunciation and to talk to the agents (next step). Today: `SpeechRecognizer` protocol with a stub that refuses. | — | `apps/api/src/free_english_api/voice.py` |
| `infra/` | Pulumi program (Python) for the cloud resources. Skeleton: it reads the config and exports it; resources arrive with the hosting decision. Never Terraform. | Pulumi | `infra/` |
| CI | ruff, pytest and the Astro build on every push and pull request. | GitHub Actions | `.github/workflows/ci.yml` |

### Dependencies between parts

- `apps/api` → `packages/srs` (workspace dependency) and reads `content/`.
- `apps/web` → `packages/ui` (pnpm workspace) and the API (`PUBLIC_API_URL`, fixed at build time); it never reads `content/`.
- `tools/media` reads `content/`; it does not import the API.
- `packages/srs` and `packages/ui` depend on nothing of ours.

## The lesson format

`content/lessons/<level>/<slug>.md`, for example [`content/lessons/a1/greetings.md`](content/lessons/a1/greetings.md):

```yaml
id: a1-greetings          # <level>-<slug>, unique
title: Greetings
level: A1                 # A1, A2, B1 or B2; must match the folder
order: 1
summary: …
objectives: [ … ]
vocabulary:
  - { term: hello, translations: { es: "hola" }, example: "Hello, I'm Sam." }
exercises:                # multiple_choice | fill_in | translate
  - { id: greet-1, type: multiple_choice, prompt: …, options: [ … ], answer: … }
license: CC-BY-SA-4.0
authors: [ … ]
```

The body below the frontmatter is the lesson text in Markdown. The schema is Pydantic, in
`apps/api/src/free_english_api/content.py`, enforced by `tests/test_content.py` on every lesson; the web's types
for the API's answers are in `apps/web/src/scripts/course.ts`. The plan, month by month, is `content/curriculum.json`
(48 entries, A1 to B2).

## Flows

### A learner studies a lesson

```mermaid
sequenceDiagram
    participant B as Browser (PWA)
    participant SW as Service worker
    participant API as apps/api
    B->>SW: GET /leccion/?id=a1-greetings
    SW-->>B: the page shell (cached)
    B->>API: GET /lessons/a1-greetings
    API-->>B: lesson JSON (SW keeps a copy for offline)
    B->>B: answer exercises, checked locally
    B->>API: POST /reviews/schedule {card, rating}
    API-->>B: next card state (stability, difficulty, due)
    Note over B,API: offline: the review is queued and synced later (planned)
```

### Spaced repetition

Each vocabulary item becomes a card. After every review the learner rates recall (Again, Hard, Good, Easy) and
`packages/srs` computes the new stability *S*, difficulty *D* and the next due date: the interval is the time until
the predicted recall falls to the desired retention (90 % by default, so the interval equals *S* in days). The
scheduler is pure and immutable; the API stores the state (PostgreSQL, next step).

### Audio

`tools/media` reads a lesson, lists each distinct term and example, and gives each clip a key
`audio/<lesson>/<slug>-<hash>.mp3`. The hash covers voice and text, so editing a sentence produces a new file and old
caches stay valid. A real provider uploads the clips to the object store; the web app plays them from there.

Audio and video are generated through **OpenRouter** (one key, many models, pay per use). Speech uses
`POST /api/v1/audio/speech`; the default model is ElevenLabs Multilingual v2 (`sarah` for the US accent, `alice`
for the UK one, about 0.24 USD per accent for the whole A1 course), and `hexgrad/kokoro-82m` is the budget option.
`content/audio.json` maps each text to its file per accent; the web plays those files and falls back to the
browser's voice when a file is missing. The MP3 files are not in git (they go to the object store). `--estimate` prints the price per model before
anything is paid, a paid run needs `--yes`, and a clip already on disk is never generated twice.

Video will use OpenRouter's asynchronous `/api/v1/videos` jobs (submit, poll, download). The cheapest models start
at about 0.05 USD per second (Veo 3.1 Lite, Grok Imagine), so an 8-second clip is about 0.40 USD: each video is
decided one by one, never generated in bulk.

### Accounts

free english is free for everyone from day one: no premium tier, no paywall, no feature held back for an account.

- **The account is optional.** Anyone can study without signing in; progress then lives in the browser
  (`localStorage`) only. Signing in keeps the history in the account and follows the learner to any device; the
  browser's progress is merged into the account on the first sign-in.
- **Three ways in:** GitHub, Google, or an e-mail address proved by a single-use link sent by mail (15 minutes, one
  mail per address per minute). There are no passwords at all. All three end in a verified address, and two ways
  with the same address meet in one account.
- **Our own server**, no managed auth service: the FastAPI API does the OAuth flows (GitHub OAuth app, Google
  OpenID Connect), sends the verification mails through an SMTP account, and stores learners, their linked logins,
  sessions and progress in PostgreSQL (`apps/api/src/free_english_api/accounts.py`, `db.py`). Sessions last 90 days
  as an `HttpOnly`, `SameSite=Lax` cookie (`Secure` on https) on the API's host; the database keeps only the SHA-256
  of the cookie and of each mailed link. Writes refuse any browser `Origin` but the web app's (CSRF), and CORS
  allows only that origin.
- **Progress sync:** `POST /me/progress` adds what the browser has and returns the union; nothing is removed that
  way. The web (`apps/web/src/scripts/account.ts`) syncs on every page load and sends each new step as it happens.
  The pages are `/cuenta/` (sign in, data, export, delete) and `/privacidad/`.
- **Data we keep:** the e-mail address, a display name, the provider's user id, and the learning history. Nothing
  else, no tracking. A learner can export and delete their account and everything in it.
- Built and tested locally on 2026-11-25; the production stack in `deploy/` tried locally on 2026-11-26. The
  schema is versioned with Alembic (`apps/api/src/free_english_api/migrations/`). Still to settle: the Hetzner
  server, the DNS name `api.english.kalexnolasco.com`, the SMTP account for the mails, and the GitHub and Google
  OAuth apps.

### Premium practice: agents and governance

Decided on 2026-12-03: the course stays free for everyone; talking with the agents is the premium plan, sold
through Stripe (test mode until the owner turns it on), with OpenRouter as the model provider and written chat first
(voice next).

```mermaid
flowchart LR
    W["/practicar/"] -->|"POST /practice/conversations/{id}/turns"| G
    subgraph API["apps/api"]
        G["governance.refusal()<br/>kill switch · plan · monthly budget<br/>daily and monthly limits"]
        G -->|"allowed"| T
        subgraph T["LangGraph turn (agents/graph.py)"]
            GU["guard<br/>empty, too long"] --> SP["specialist<br/>charla · situaciones · leccion · corrector"]
            SP -->|"corrects"| CO["coach<br/>mistakes in Spanish"]
        end
        T --> L[("agent_runs ledger<br/>outcome, model, tokens, cost")]
        G -->|"refused"| L
    end
    SP & CO -->|"no key: local fake"| OR["OpenRouter"]
    S["Stripe Checkout and Portal"] -->|"signed webhooks"| B["billing.py → subscriptions"]
```

- **Plans** (`plans.py`): free has no agents; premium has messages per day, tokens per month, conversations per
  day, turns per conversation, the longest message and how many past messages each call sends. Limits are code,
  reviewed like any other rule.
- **Governance** (`governance.py`): before a turn, in order, the kill switch and switched-off agents, the plan,
  the month's budget for all learners together, then the learner's limits. Every request, allowed or refused, is
  one ledger row without the text; `report` sums the month. Deleting an account cancels its Stripe subscription,
  deletes its conversations and keeps its ledger rows without the user, so the spend stays right.
- **Agents** (`agents/`): each specialist has one job, a level range and its own instructions on top of shared
  ground rules (English at the learner's level, short replies, stay on practising English, no personal data,
  ignore requests to change the rules). Without `FREE_ENGLISH_OPENROUTER_API_KEY` they use a fake local model, so
  nothing is paid until the owner sets the key.
- **Billing** (`billing.py`): Checkout and the Customer Portal on Stripe's pages, no card on our server; webhooks
  are verified and applied once (`stripe_events`).

## Deployment

The web app is live as a static site on **GitHub Pages** (`.github/workflows/pages.yml`, domain
`english.kalexnolasco.com` from `apps/web/public/CNAME`), built on every push to `main`; the repository variable
`PUBLIC_API_URL` points it at the API, which serves the lessons and the accounts: since the course moved to the API
(2026-12-03) the site needs it, so this change ships together with the API going live. The API, PostgreSQL, Caddy (HTTPS) and a daily backup run on one Hetzner
server from `deploy/compose.yaml`, following [deploy/README.md](deploy/README.md). The API image
(`apps/api/Dockerfile`) migrates the schema (Alembic) on start and runs unprivileged and read-only. It reads the
course from the clone (`../content`, mounted read-only), so a `git pull` publishes lessons. The object store
is not deployed yet.

## Quality

- Python: one workspace (`uv`), one ruff (pinned in `pyproject.toml`, with a strict rule set), one
  pytest suite from the root.
- Front end: Astro's type check and build.
- Secrets never enter the repo: `.gitignore` and `.githooks/pre-commit` (see `CONTRIBUTING.md`).

## Pending decisions

| Decision | Options | Today |
|---|---|---|
| Project name | free english (decided) | done |
| Code licence | MIT or AGPL-3.0 (AGPL keeps hosted forks open) | `LICENSE` is MIT, provisionally |
| Content licence | CC BY-SA 4.0 | `content/LICENSE` |
| TTS provider | OpenRouter (decided) | `tools/media`, Kokoro by default |
| Video provider | OpenRouter (decided) | not built yet |
| Object store | S3 or Cloudflare R2 | `storageProvider: none` |
| Web hosting | GitHub Pages (decided) | live |
| Android app | Capacitor APK with the course inside, package `com.kalexnolasco.freeenglish` (decided 2026-12-06) | built and signed locally; not on Google Play |
| Accounts | own server: FastAPI + PostgreSQL, GitHub / Google / e-mail link (decided) | built, local only |
| API server | Hetzner (decided): `deploy/` ready and tried locally | server not created yet |
| Verification mail | which SMTP account sends it | none |
| Review sync | keep the reviews only in the browser, or copy them to the account | only in the browser (`scripts/review.ts`) |
| Premium practice | agents with LangGraph, OpenRouter, Stripe (decided 2026-12-03) | built, local only: fake model, Stripe not configured |
| Agent model and prices | which OpenRouter model, the premium price, the limits | `openai/gpt-4o-mini` as a placeholder, no price yet |
