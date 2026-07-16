# Runbook

<!-- Operational reference: how to run, debug, and deploy this system.
     Update whenever setup steps or deploy procedures change. -->

## Local development

### Full stack via Docker (recommended)

```bash
# 1. Create nurvobackend/.env with API keys (see .env.example).
# 2. From the repo root:
docker compose -f infra/docker-compose.yml build --no-cache && \
  docker compose -f infra/docker-compose.yml up --force-recreate

# Frontend:        http://localhost:8080  (nginx proxies /api/* and /api/chat/ to the backend)
# Backend (direct, for debugging): http://localhost:8000

# Stop:
docker compose -f infra/docker-compose.yml down
```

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
| `OPENAI_API_KEY` | yes | — | OpenAI key (also used by DALL·E 3) |
| `OPENAI_MODEL` | no | `gpt-4o` | Scenario generation + scoring |
| `OPENAI_CONVERSATION_MODEL` | no | `gpt-4.1-mini` | NPC chat + interjections |
| `OPENAI_TIMEOUT` | no | `30` | OpenAI request timeout (s) |
| `DALLE_MODEL` / `DALLE_SIZE` / `DALLE_QUALITY` / `DALLE_TIMEOUT` | no | `dall-e-3` / `1792x1024` / `standard` / `60` | Background image generation |
| `ELEVENLABS_API_KEY` | yes | — | TTS + Scribe STT |
| `ELEVENLABS_TTS_MODEL` | no | `eleven_flash_v2_5` | TTS model |
| `ELEVENLABS_PATIENT_*` / `ELEVENLABS_FAMILY_{0,1,2}_*_VOICE_ID` | no | fall back to patient default | Per-role, per-gender voice IDs |
| `GAME_TIME_LIMIT` | no | `480` | Base game length (s); overridden per difficulty |
| `PROACTIVE_ENABLED` | no | `true` | Idle-triggered NPC speech on/off |
| `PROACTIVE_IDLE_THRESHOLDS` | no | `25,20,15` | Idle seconds per streak before NPC speaks |
| `PROACTIVE_COOLDOWN_SECONDS` | no | `10` | Min gap between proactive events |
| `PROACTIVE_ENDGAME_GUARD_SECONDS` | no | `30` | Suppress proactive speech near timeout |
| `RECONNECT_GRACE_SECONDS` | no | `10` | WebSocket reconnect grace window |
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

## Database setup (one-time)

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
```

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

### Deploy
```bash
docker compose -f infra/docker-compose.yml build --no-cache && \
  docker compose -f infra/docker-compose.yml up -d --force-recreate
```
Production nginx routes `/api/` (REST) and `/api/chat/` (WebSocket) directly to the FastAPI
backend; port `8000` is for internal upstream only — do not expose it.

## Troubleshooting

### Game sessions vanish after a backend restart
**Cause:** Sessions are stored **in memory only** (`session_store.py`); there is no database.
**Fix:** Expected for MVP — re-generate the scenario. Durable sessions require the planned
Supabase work; don't rely on session continuity across restarts.

### WebSocket won't connect / "session not found"
**Cause:** Wrong path or an unknown/expired `session_id`. The client must connect to
`ws://<host>/api/chat/{session_id}` with a valid id from `POST /api/scenario/generate`.
**Fix:** Confirm the session was generated (and that the backend hasn't restarted — sessions are
in-memory). In dev, ensure Vite's `/api` proxy has `ws: true` so the upgrade reaches the backend.

### Background image never appears
**Cause:** DALL·E generation is async; the client polls until ready.
**Fix:** Confirm `GET /api/scenario/{id}/background` returns `ready` with a URL; check
`OPENAI_API_KEY` quota and `DALLE_TIMEOUT`.
