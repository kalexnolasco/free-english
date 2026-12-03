# Deploying the API on Hetzner

The API (the course and the accounts), its PostgreSQL, Caddy (HTTPS) and a daily backup on one small server. The
web app stays on GitHub Pages; it only needs the API's address at build time, and gets every lesson from the API.

> **Owner:** maintainer · **Last reviewed:** 2026-12-03

```mermaid
flowchart LR
    B["Browser<br/>english.kalexnolasco.com<br/>(GitHub Pages)"] -->|"HTTPS + session cookie"| C
    subgraph S["Hetzner server · deploy/compose.yaml"]
        C["caddy<br/>:80 :443"] --> A["api<br/>FastAPI :8000"]
        A --> P[("postgres 17")]
        K["backup<br/>daily pg_dump"] --> P
    end
    A -->|"SMTP"| M["mail account"]
    A -->|"OAuth"| O["GitHub · Google"]
```

## 1. The server

- A Hetzner Cloud server with Debian 13 or Ubuntu 24.04. The smallest shared-CPU type with 4 GB is plenty;
  check the current price in the Hetzner console.
- Sign in with an SSH key, not a password.
- A Hetzner Cloud firewall: 22/tcp only from your own address, 80/tcp and 443/tcp from anywhere. Nothing else:
  the database never publishes a port.

## 2. DNS (DonDominio)

| Type | Name | Value |
|---|---|---|
| A | `api.english` | the server's IPv4 |
| AAAA | `api.english` | the server's IPv6 |

Caddy asks Let's Encrypt for the certificate on its first start, so the name must already point to the server.

## 3. Install and start

```bash
# on the server, as a user in the docker group
curl -fsSL https://get.docker.com | sh          # Docker Engine and the compose plugin
git clone https://github.com/kalexnolasco/free-english.git && cd free-english/deploy
cp .env.example .env && chmod 600 .env          # fill it in (step 4); never commit it
docker compose up -d --build
curl https://api.english.kalexnolasco.com/health   # {"status":"ok",...}
```

On start the API brings the database to the newest schema (`python -m free_english_api.migrate`), then serves
as an unprivileged user in a read-only container.

## 4. What goes in `deploy/.env`

| Value | Where it comes from |
|---|---|
| `POSTGRES_PASSWORD` | a long random value, e.g. `openssl rand -base64 32`; keep a copy in your password manager |
| `FREE_ENGLISH_SMTP_*`, `FREE_ENGLISH_MAIL_FROM` | the mail account that sends the sign-in links (any SMTP provider with STARTTLS on 587) |
| `FREE_ENGLISH_GITHUB_CLIENT_*` | GitHub → Settings → Developer settings → OAuth Apps → New. Homepage `https://english.kalexnolasco.com`, callback `https://api.english.kalexnolasco.com/auth/github/callback` |
| `FREE_ENGLISH_GOOGLE_CLIENT_*` | Google Cloud console → APIs & Services → Credentials → OAuth client (Web). Redirect URI `https://api.english.kalexnolasco.com/auth/google/callback`; the consent screen asks for the privacy page `https://english.kalexnolasco.com/privacidad/` |
| `FREE_ENGLISH_OPENROUTER_API_KEY`, `FREE_ENGLISH_AGENT_*` | the premium agents' model; without the key they use a free local fake model. Set the model's real prices (USD per million tokens) so the budget is right |
| `FREE_ENGLISH_AGENTS_MONTHLY_BUDGET_USD`, `…_ENABLED`, `…_DISABLED` | governance: the month's spend cap for all learners, the kill switch, agents switched off |
| `FREE_ENGLISH_STRIPE_*` | Stripe → Developers: the API key, a Product with a monthly Price (its id), and a webhook to `https://api.english.kalexnolasco.com/billing/webhook` with the events `checkout.session.completed` and `customer.subscription.*` (its signing key) |
| `FREE_ENGLISH_ADMIN_EMAILS` | who may read `/admin/governance` |

A way in shows up on `/cuenta/` only when its values are set, so the API can go live with e-mail alone and add
GitHub or Google later (`docker compose up -d` after editing `.env`).

## 5. Turn accounts on in the web app

```bash
gh variable set PUBLIC_API_URL --repo kalexnolasco/free-english --body https://api.english.kalexnolasco.com
gh workflow run pages.yml --repo kalexnolasco/free-english   # or push to main
```

Without that variable the site has no API: no lessons and no account. Set it only once `/health` answers.

## 6. Day to day

| Task | Command (in `deploy/`) |
|---|---|
| New or edited lessons | `git pull` (the API reads `../content` from the clone; nothing to rebuild) |
| Update the code after a push | `git pull && docker compose up -d --build` |
| Logs | `docker compose logs -f api caddy` |
| Status | `docker compose ps` |
| Backups | `ls backups/` (one `.sql.gz` a day, 14 days kept) |
| Agents: spend and limits | `docker compose exec api python -m free_english_api.governance report` |
| Give premium by hand | `docker compose exec api python -m free_english_api.governance grant <email> premium` |
| Restore a backup | `gunzip -c backups/<file>.sql.gz \| docker compose exec -T postgres psql -U free_english -d free_english` (into an empty database) |

Copy the backups off the server as well (a Hetzner Storage Box, or `rsync` to another machine): a backup on the
same disk does not survive the loss of the server.

## Tried locally

The whole stack was run on a workstation on 2026-11-26 with `API_DOMAIN=localhost` (Caddy's own certificate),
`BIND_IP=127.0.0.1` and ports 28080/28443: health over HTTPS, security headers, the migration at start, the API
as uid 10001, and a backup restored into a scratch database (6 tables, schema `0001`). Not tried yet: a real
domain with Let's Encrypt, a real SMTP account and the real GitHub and Google apps.
