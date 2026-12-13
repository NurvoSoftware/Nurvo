# Runbook

<!-- Operational reference: how to run, debug, and deploy this system.
     Update whenever setup steps or deploy procedures change. -->

## Local development

### Full stack via Docker (recommended)

The app now requires Postgres + login. The **dev override** adds a Postgres service,
auto-loads the schema, and seeds a login account — so one command brings up everything:

```bash
# 1. Create nurvobackend/.env with API keys (see .env.example) — OPENAI_API_KEY +
#    ELEVENLABS_API_KEY. DATABASE_URL / JWT_SECRET_KEY are supplied by the override.
# 2. From the repo root:
docker compose -f infra/docker-compose.yml -f infra/docker-compose.dev.yml up --build

# Frontend:  http://localhost:8080   Backend (debug): http://localhost:8000   Postgres: :5432

# Stop:
docker compose -f infra/docker-compose.yml -f infra/docker-compose.dev.yml down
# Reset the DB (re-run schema + re-seed on next up):
docker compose -f infra/docker-compose.yml -f infra/docker-compose.dev.yml down -v
```

**Seeded dev login (local only):** `dev@nurvo.local` / `nurvodev123` (use the email/password
form on the login page). The base `docker-compose.yml` alone has **no** database — it is the
deployment-clean artifact; the dev DB, seed account, and dev secret live only in the override.

**Google login (optional):** to exercise it locally, set `GOOGLE_CLIENT_ID` / `GOOGLE_CLIENT_SECRET`
in `nurvobackend/.env` and add `http://localhost:8000/api/auth/google/callback` as an authorized
redirect URI on your Google OAuth client. Email/password (above) needs none of this.

### Backend only (FastAPI)

```bash
cd nurvobackend
pip install -r requirements.txt
uvicorn main:app --reload    # http://localhost:8000
```

### Frontend only (Vite)

```bash
cd nurvofronted
npm install
npm run dev                  # http://localhost:5173
```

> The Vite dev server proxies `/api` (REST + WebSocket) → `http://localhost:8000`, so just run
> the backend alongside it. Set `VITE_USE_MOCK_API=true` in `nurvofronted/.env.development` to
> run the UI with no backend at all.

## Environment variables

Backend vars live in `nurvobackend/.env` (template: `nurvobackend/.env.example`).

| Variable | Required | Default | Description |
|----------|----------|---------|-------------|
| `OPENAI_API_KEY` | yes | — | OpenAI key (also used for the background image). The backend does not start without it |
| `OPENAI_MODEL` | no | `gpt-4o` | Scenario generation + scoring |
| `OPENAI_CONVERSATION_MODEL` | no | `gpt-4.1-mini` | NPC chat + interjections |
| `OPENAI_TIMEOUT` | no | `30` | OpenAI request timeout (s) |
| `IMAGE_MODEL` / `IMAGE_SIZE` / `IMAGE_QUALITY` / `IMAGE_TIMEOUT` | no | `gpt-image-2.6-flare` / `1536x1024` / `medium` / `60` | Background image generation. Sizes: `1024x1024`, `1536x1024`, `1024x1536`; quality: `low` / `medium` / `high`. The old `DALLE_*` names are ignored |
| `ELEVENLABS_API_KEY` | yes | — | TTS + Scribe STT |
| `ELEVENLABS_TTS_MODEL` | no | `eleven_flash_v2_5` | TTS model |
| `ELEVENLABS_PATIENT_*` / `ELEVENLABS_FAMILY_{0,1,2}_*_VOICE_ID` | no | fall back to patient default | Per-role, per-gender voice IDs |
| `GAME_TIME_LIMIT` | no | `480` | Base game length (s); overridden per difficulty |
| `PROACTIVE_ENABLED` | no | `true` | Idle-triggered NPC speech on/off |
| `PROACTIVE_IDLE_THRESHOLDS` | no | `25,20,15` | Idle seconds per streak before NPC speaks |
| `PROACTIVE_COOLDOWN_SECONDS` | no | `10` | Min gap between proactive events |
| `PROACTIVE_ENDGAME_GUARD_SECONDS` | no | `30` | Suppress proactive speech near timeout |
| `RECONNECT_GRACE_SECONDS` | no | `10` | WebSocket reconnect grace window |
| `FAMILY_EMOTION_ENABLED` | no | `true` | Family emotion scores driven by the nurse's empathy behaviour. `false` = relatives behave as before the feature (takes effect for scenarios generated after a restart). Per-sentence trace: lines from `nurvo.family_emotion` in the backend log |
| `DATABASE_URL` | yes | — | asyncpg connection string, e.g. `postgresql+asyncpg://postgres:1234@localhost:5432/nurvo` |
| `GOOGLE_CLIENT_ID` | yes | — | OAuth 2.0 client ID from Google Cloud Console |
| `GOOGLE_CLIENT_SECRET` | yes | — | OAuth 2.0 client secret from Google Cloud Console |
| `GOOGLE_REDIRECT_URI` | yes | `http://localhost:8000/api/auth/google/callback` | Must match an Authorized redirect URI in Google Cloud Console |
| `FRONTEND_URL` | yes | `http://localhost:5173` | Used to build the post-OAuth redirect back to the SPA |
| `JWT_SECRET_KEY` | yes | — | Random secret for signing JWTs — change before deploy |
| `JWT_EXPIRE_DAYS` | no | `7` | JWT lifetime in days |

Frontend vars (`nurvofronted/.env.development`): `VITE_USE_MOCK_API`.

## Google Cloud Console setup (one-time)

1. Go to **APIs & Services → Credentials** in Google Cloud Console.
2. Create or open an OAuth 2.0 Client ID (Web application).
3. Add `http://localhost:8000/api/auth/google/callback` to **Authorized redirect URIs**.
4. Copy the Client ID and Client Secret into `nurvobackend/.env`.

## Database setup

**Docker dev path (recommended):** automatic. The dev override (`infra/docker-compose.dev.yml`)
runs `infra/db-init/` on an empty volume in filename order — schema → `password_hash` migration →
seed account. Nothing to run by hand; `down -v` then `up` re-seeds.

**Non-Docker path** (pointing `DATABASE_URL` at your own Postgres): create the schema and apply the
migrations manually:

Create the schema from `nurvo_schema.sql` (pgAdmin or psql, against the `nurvo` database),
then apply every migration in order.

## Migrations

Numbered plain SQL in `nurvobackend/migrations/`, applied by hand. No Alembic: it exists to
autogenerate diffs from ORM models and this project has no ORM. Every file is idempotent
(`IF EXISTS` / `IF NOT EXISTS`), so re-running is harmless — that is the tracking mechanism
until there are enough of them to justify a `schema_migrations` table.

```bash
cd nurvobackend
set -a; . ./.env; set +a
PG_URL="${DATABASE_URL/postgresql+asyncpg:\/\//postgresql://}"

psql "$PG_URL" -v ON_ERROR_STOP=1 -f migrations/001_add_users_role.sql
psql "$PG_URL" -v ON_ERROR_STOP=1 -f migrations/002_add_classes.sql
psql "$PG_URL" -v ON_ERROR_STOP=1 -f migrations/003_add_assignments.sql
psql "$PG_URL" -v ON_ERROR_STOP=1 -f migrations/004_isbar_jse.sql
psql "$PG_URL" -v ON_ERROR_STOP=1 -f migrations/005_add_class_description.sql
```

> **An existing Docker dev database needs this too.** `infra/db-init/` only runs on an empty
> volume, so a volume created before a migration was added never gets it. Either reset
> (`down -v`, losing local data) or apply the file to the running container:
> `docker exec -i nurvo-db psql -U nurvo -d nurvo -v ON_ERROR_STOP=1 < nurvobackend/migrations/005_add_class_description.sql`
> Without `005`, creating or listing a class fails (`column "description" does not exist`).

> `004` (ISBAR/JSE scoring) assumes `infra/db-init/04-sbar-analysis.sql` has run — the score
> INSERT still lists `sbar_analysis`. A database missing it fails every persist (logged, but
> the session is lost), so apply that first if `score_results.sbar_analysis` is absent.

> **Apply migrations before deploying the backend that reads them.** Ship `001` after the
> code and every authenticated request 500s on `UndefinedColumnError` — which `/auth/me`
> turns into a silent logout for every user on the platform. The reverse order is safe:
> queries all use explicit column lists, so a new column is invisible to a running backend.

Migrations are **not** auto-applied on startup. `main.py`'s lifespan catches DB errors and
degrades to running without persistence, so a failed DDL would vanish exactly the way the
`persist.py` bug did.

> Nothing enforces that a migration was run. This section used to carry three loose `ALTER`
> statements; two of them had reached the database and one (`users.password_hash`) had not,
> which is why `POST /auth/login` was 500ing. `001` folds that fix in.

### Make the first admin

Roles are assigned at `/admin`, which only an admin can reach — so the first one is made by
hand. This is deliberately not in a migration: migrations are environment-independent and
committed to git; a personal email address is neither.

```sql
UPDATE public.users SET role = 'admin' WHERE email = 'you@example.com';
```

Then reload the app — `authStore` re-fetches `/api/auth/me` on every load, so the new role
takes effect immediately with no logout and no token refresh.

**Production:** run `infra/db-init/04-sbar-analysis.sql` once before deploying the SBAR release —
`persist.py` writes `sbar_analysis`, and without the column every completed-session write fails
(logged, scorecard still returned, but nothing is saved).

## Common tasks

### Run tests
```bash
# Backend — plain unittest; pytest is not a dependency. tests/ has no __init__.py,
# so `unittest discover` cannot import it; run the files directly.
cd nurvobackend
for f in tests/test_*.py; do PYTHONPATH=. python "$f"; done

# Integration tests hit a real database and skip themselves if none is reachable.
# They create throwaway rows and delete them; safe against the local dev DB.
for f in tests/integration/test_*.py; do PYTHONPATH=. python "$f"; done

cd nurvofronted && npm run test:unit   # frontend Vitest
```

> Class exports need `python-docx` and `openpyxl` (in `requirements.txt` since the export
> feature). An environment built before that must `pip install -r requirements.txt` again, or
> the backend fails at import (`routers/classes.py` loads the builders) and
> `tests/test_export_builders.py` cannot run.

> Known failure: `src/__tests__/LevelSelectView.spec.ts` collects **0 tests** and errors on
> Windows with `Received 'file:///Nurvo_logo.png'`. Components referencing that public asset
> (`NavBar`, `LoginView`, `AuthCallbackView`) cannot be transformed under vitest, because
> `fileURLToPath('file:///Nurvo_logo.png')` has no drive letter and throws. The file has
> therefore never run. `routerRoleGuard.spec.ts` works around it by stubbing the two
> components it pulls in; a real fix belongs in the vitest/vite asset config.

### Run linter / type-check
```bash
cd nurvofronted && npm run type-check   # vue-tsc
cd nurvofronted && npm run lint         # eslint + oxlint + prettier
# Backend: ruff (per agentkit .claude/rules), e.g. `ruff check nurvobackend`
```

### CI
`.github/workflows/ci.yml` runs on every pull request and on pushes to `main`: the backend
unit test files (`tests/test_*.py`, Python 3.11, placeholder env values) and the frontend
type check + vitest (Node 20). It does **not** run `tests/integration/` (needs Postgres), the
linters, or a Docker build — run those locally. `main` has no branch protection, so a red
check does not block a merge by itself.

### Deploy
```bash
docker compose -f infra/docker-compose.yml build --no-cache && \
  docker compose -f infra/docker-compose.yml up -d --force-recreate
```
Production nginx routes `/api/` (REST) and `/api/chat/` (WebSocket) directly to the FastAPI
backend; port `8000` is for internal upstream only — do not expose it.

### Vercel acceptance site (not production)
A second, hosted copy for the customer to check features: Vercel project `nurvo-demo` (free
plan), https://nurvo-demo.vercel.app (also `nurvo-demo-chi.vercel.app`), backend and database
both in Singapore. `vercel.json` declares two services — `frontend` (Vite build of `nurvofronted/`) and
`backend` (`nurvobackend/main.py`, Python 3.12 from `.python-version`) — and routes `/api/*`
(HTTP and WebSocket) to the backend, everything else to the SPA. Security headers for the SPA
are repeated there because nginx is not in front; keep them in step with `nginx.conf`.

```bash
# Deploy from a clean export of the tracked files, never from the working tree
# (it holds untracked private folders; .vercelignore is the second guard).
git archive HEAD vercel.json .vercelignore nurvofronted nurvobackend | tar -x -C <empty dir>
cd <empty dir> && vercel link --yes --project nurvo-demo
vercel deploy            # preview (login-protected); check with `vercel curl /api/health`
vercel deploy --prod     # public address
```
In Git Bash set `MSYS_NO_PATHCONV=1` before `vercel curl /path`, or the path is rewritten.
Deploys are manual: `vercel git connect` to this repository failed on 2026-12-13 (the Vercel
GitHub app is not installed on the `NurvoSoftware` organisation), so a push does not deploy.

Settings on the Vercel project (Production + Preview):

| Name | Value |
|------|-------|
| `OPENAI_API_KEY` | pasted by the account owner. Without it every `/api` request is a 500 (the backend fails at import) |
| `JWT_SECRET_KEY` | random, generated for this site |
| `DATABASE_URL` | the database's **unpooled** URL (`NEON_DATABASE_URL_UNPOOLED`) reduced to `?sslmode=require`. The provider's URL carries extra query parameters (e.g. `channel_binding`); asyncpg treats unknown ones as server settings, so they were dropped rather than tried |

Not set on purpose: ElevenLabs keys (voice is skipped; play by typing) and the Google OAuth
client (the Google button does not work there; log in with the test accounts).

Database: Neon Postgres from the Vercel Marketplace (resource `nurvo-demo-db`, its own
settings are prefixed `NEON_`). Apply `infra/db-init/01-schema.sql`, `02-password-hash.sql`,
`04-sbar-analysis.sql`, then `nurvobackend/migrations/001`–`005` in order (not `03` — that is
the public dev account). Test accounts are rows in `users` with a bcrypt `password_hash` and a
`role`; use random passwords, never the dev password from this repository.

Measured on 2026-12-13 with one player: scenario 5–6 s, background image ready in 7–10 s
(a 260–270 KB JPEG data URL), scoring 5–6 s; chat, record, scoring, history, class grades and
the three exports all worked, and `nurvo.family_emotion` lines appear in `vercel logs --expand`.

Known limits — the reason this is not a production target:
- In-progress games are in process memory (`session_store.py`). Vercel can start a second
  instance or recycle one; then the game is gone or the background image never turns `ready`.
- A WebSocket is closed when the function reaches its time limit (300 s on the free plan); the
  client reconnects, but only finds its game if it lands on the same instance.
- The free plan is for non-commercial use.
- Not tried: several players at once, a game past the 300 s mark, voice, Google login.
- Any logged-in account can start unlimited games; keep a spending limit on the OpenAI account.

## Security headers & AppScan remediation

The app sets a baseline of HTTP security headers in two layers (see ARCHITECTURE ADR 2026-06-20):
- **nginx** (`nurvofronted/nginx.conf`, `location /`) — for the static SPA.
- **FastAPI** (`nurvobackend/middleware/security_headers.py`) — for every `/api/*` response, plus
  `Cache-Control: no-store`.

Headers: `Content-Security-Policy`, `X-Content-Type-Options: nosniff`, `Referrer-Policy`,
`Cross-Origin-Opener-Policy: same-origin`, `Cross-Origin-Embedder-Policy: credentialless`,
`Cross-Origin-Resource-Policy: same-origin`, `Strict-Transport-Security: max-age=31536000;
includeSubDomains`. The Inter font is self-hosted (`@fontsource/inter`) — no Google Fonts CDN.

**Verify after deploy:** `curl -I https://<host>/` and `curl -I https://<host>/api/health` — each
header should appear exactly once; the API response must carry `Cache-Control: no-store`.

**Operator-side findings (NOT fixable in this repo — the prod edge is IIS/ARR, not our nginx):**
- **#1 Unenforced encryption** — configure IIS/ARR to redirect HTTP→HTTPS and add `Strict-Transport-Security`
  with `preload` at the edge (then submit to the HSTS preload list).
- **#6 Spring Boot Actuator exposed** — the prod `/nurvo/api/` showed a Spring actuator (the legacy
  digiRunner, removed from this repo on 2026-06-08). Restrict it to authenticated users or remove it
  from the production deployment.
- If the app is ever moved back to loading the Google Fonts CDN, re-add Subresource Integrity — but
  prefer keeping the font self-hosted (the CDN CSS is UA-dependent, so SRI hashes are fragile).

## Troubleshooting

### Game sessions vanish after a backend restart
**Cause:** *Live* session state is held **in memory** (`session_store.py`). Postgres persists only
*completed* sessions (via `persist.py`, after scoring) — an in-progress game has no DB row yet.
**Fix:** Expected for MVP — re-generate the scenario. Don't rely on in-progress session continuity
across restarts; durable live sessions would require backing `session_store` with the DB.

### WebSocket won't connect / "session not found"
**Cause:** Wrong path or an unknown/expired `session_id`. The client must connect to
`ws://<host>/api/chat/{session_id}` with a valid id from `POST /api/scenario/generate`.
**Fix:** Confirm the session was generated (and that the backend hasn't restarted — sessions are
in-memory). In dev, ensure Vite's `/api` proxy has `ws: true` so the upgrade reaches the backend.

### Background image never appears
**Cause:** Image generation is async; the client polls until ready. A failed or timed-out
request is logged as a warning and the game keeps its built-in background.
**Fix:** Confirm `GET /api/scenario/{id}/background` returns `ready` with a `data:image/jpeg`
value; check the backend log for `Image generation failed`, the `OPENAI_API_KEY` quota,
`IMAGE_MODEL` (OpenAI retires image models — DALL·E 3 stopped on 2026-05-12) and `IMAGE_TIMEOUT`.
