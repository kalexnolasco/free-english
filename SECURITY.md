# Security

How to report a security problem in free english, and what is in scope.

> **Owner:** maintainer · **Last reviewed:** 2026-12-09

## Reporting

Report it **privately** with GitHub's form:
[Report a vulnerability](https://github.com/kalexnolasco/free-english/security/advisories/new). Never in a public
issue, pull request or discussion. Puedes escribir en español.

Say what you found, how to reproduce it and what an attacker gets. You will get an answer within a week; a fix for a
confirmed problem ships as soon as it is ready, and you are credited in the advisory unless you prefer not to be.

## Scope

| In scope | Out of scope |
|---|---|
| The API (`apps/api`): accounts, sessions, progress, premium practice, billing webhooks | Reports from automated scanners with no working proof |
| The web (`apps/web`) and the Android app (`apps/android`) | Denial of service by volume, spam, social engineering |
| The production setup in `deploy/` | Third-party services (GitHub, Google, Stripe, OpenRouter) themselves |
| A secret committed to the repository | Missing security headers with no concrete impact |

Test only against your own local copy (see the README); do not test against the live site or other people's
accounts.

## What the project does to stay safe

- No secrets in the repository: `.gitignore` and `.githooks/pre-commit` refuse keys and tokens; production values
  live in the server's `deploy/.env`.
- Accounts are optional and hold little: an e-mail, progress, the plan. A learner can export (`GET /me/export`) and
  delete (`DELETE /me`) everything at any time.
- The premium agents never store the learner's text; the ledger keeps counts and cost only.
- Dependencies are updated monthly by Dependabot, and CI must pass first.
