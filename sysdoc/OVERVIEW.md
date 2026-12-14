# System Overview

<!-- Keep this file up to date whenever a major feature ships.
     Goal: a new team member reads this and understands the system in 5 minutes. -->

## What this system does

Nurvo (護理溝通情境遊戲) is an AI-powered training game for nursing communication skills.
A nurse plays through a procedurally generated clinical scenario, talking (voice or text, in
Traditional Chinese) with one AI patient and three AI family members to practice pain
assessment and family communication. After the session the nurse writes a nursing record and
receives an LLM-graded scorecard across five communication dimensions. Audience: nursing
students and practicing nurses. The project is at MVP stage, deployed as a single-machine
Docker Compose stack.

## Main components

| Component | Role | Location |
|-----------|------|----------|
| Frontend SPA | Vue 3 + Vite + TS game UI (6-step flow, chat, dashboard) | `nurvofronted/` (nginx, host `:8080`→`:80`) |
| Backend API | FastAPI app: scenario gen, chat loop, scoring, STT, auth | `nurvobackend/` (host `:8000`) |
| Auth router | Google OAuth 2.0 + email/password login; issues JWT | `nurvobackend/routers/auth.py` |
| Auth/role deps | `get_current_user` (JWT → DB lookup) and `require_role(*roles)` — the only authorization primitive | `nurvobackend/routers/deps.py` |
| Admin router | List users, assign roles; `require_role("admin")` | `nurvobackend/routers/admin.py` |
| Classes router | Teachers create classes + invite codes + assignments; students join; teacher score/completion views and the anonymized leaderboard, all bounded by `joined_at` | `nurvobackend/routers/classes.py` |
| Class exports | `POST /api/classes/{id}/export` — a teacher (own class) or admin downloads the class's sessions as a gradebook (.xlsx, openpyxl), transcripts + nurse's record (.docx), or the researcher's expert validity handbook (.docx, python-docx; players anonymised as 受測者 A/B/…, optional blind version). Same `joined_at` boundary; a request naming a session outside it is refused whole (404). Built in memory per request | `nurvobackend/services/export_data.py`, `gradebook_export.py`, `handbook_export.py` |
| Assignments router | A student's assigned homework across their classes, with own progress | `nurvobackend/routers/assignments.py` |
| Sessions router | A user's own game history and per-session transcripts (owner or teacher of owner) | `nurvobackend/routers/sessions.py` |
| Migrations | Numbered plain SQL, applied by hand (no ORM, so no Alembic) | `nurvobackend/migrations/` |
| Conversation engine | NPC replies, family interjections, idle→proactive speech | `nurvobackend/services/conversation_engine.py` |
| Family emotion | Each relative carries a 0–10 emotion score (start by difficulty: 4/6/8). Every nurse sentence is read by a small model on the three Jefferson factors, using the scoring rubric's own indicator lines; code sums one point per factor and moves the score. The level (1–5) is appended to the relative's prompt per call and sets how often they interject. In memory only: never graded, stored or sent to the client; trace on the `nurvo.family_emotion` logger | `nurvobackend/services/family_emotion.py`, `nurvobackend/prompts/empathy_signal.py` |
| Session store | In-memory game state (lost on restart) | `nurvobackend/session_store.py` |
| DB persistence | asyncpg pool; best-effort write of completed sessions | `nurvobackend/db.py`, `nurvobackend/persist.py` |
| History router | Read-only past reports for the caller: `GET /api/history` (list) and `GET /api/history/{id}` (full scorecard; another user's session is a 404) | `nurvobackend/routers/history.py` |
| External AI services | LLM, image, voice (see table below) | called from `nurvobackend/services/` |

## Data flow

End-to-end request path:

1. Browser loads the Vue SPA from nginx (`:8080`).
2. SPA calls `/api/*` (REST) and `/api/chat/{session_id}` (WebSocket); the frontend nginx
   reverse-proxies both directly to FastAPI (`backend:8000`).
3. FastAPI calls out to OpenAI (text and image models) and ElevenLabs as needed.

Game lifecycle (the user journey the data follows):

1. **Generate** — `POST /api/scenario/generate {difficulty}` → GPT-4o builds the scenario;
   an OpenAI image model renders the ward background **asynchronously**, from a description
   built out of this scenario (patient age/gender/condition, the relatives and their mood; no names) (frontend polls
   `GET /api/scenario/{id}/background`). A `GameSession` is created in memory.
2. **Briefing** — frontend shows patient profile, family cards, communication challenges.
3. **Chat** — WebSocket at `/api/chat/{session_id}`: client sends `nurse_message{targets}` (one sentence may
   go to several people, recorded once; each target is read for family emotion and replies in turn); the
   conversation engine returns `npc_message` (+ `npc_audio` TTS), plus probabilistic family
   interjections and idle-triggered proactive speech, under a per-difficulty countdown.
4. **Record** — `POST /api/record/submit` stores the nurse's clinical note; status → SCORING.
5. **Score** — `POST /api/score/evaluate` → GPT-4o rubric returns weighted scores (empathy 20%,
   guided questioning 25%, family calming 15%, info gathering 25%, response fluency 15%),
   strengths, improvements, key moments, and an unscored SBAR review (S/B/A/R each
   complete/partial/missing) of the nurse's record → Dashboard.
6. **Review** — next visit to level select calls `GET /api/score/latest` (auth) and shows the
   player's previous score, weakest dimension, top improvements, and SBAR gaps. First-time
   visitors are offered the `/cookbook` walkthrough (dismissal kept in `localStorage`).
7. **History** — once persisted, the session is listed under the NavBar user menu →
   歷史遊玩報告 (`/history`, `/history/:sessionId`), read back from Postgres.

A drawn version of the game flow, with every tunable parameter named and explained, is in
`sysdoc/flowchart/` (`完整遊戲流程圖` = the flow, `遊戲流程圖參數說明` = the parameter guide;
PNG and SVG). It was drawn from the code as of 2026-12-14 and is not updated automatically.

## Key external dependencies

| Dependency | Purpose |
|------------|---------|
| OpenAI GPT-4o | Scenario generation + scoring/evaluation |
| OpenAI gpt-4.1-mini | NPC conversation + family interjections (default, configurable) |
| OpenAI `gpt-image-2.6-flare` | Async ward background image generation (default, configurable) |
| ElevenLabs TTS (`eleven_flash_v2_5`) | NPC voices, gender-aware per role |
| ElevenLabs Scribe | Nurse speech-to-text (Mandarin) |
| Google OAuth 2.0 | User authentication (authorization code flow) |
| PostgreSQL (local) | Completed session persistence; users table |

## What is intentionally out of scope

- **In-memory sessions** — `GameSession` objects are still stored in-process and lost on restart.
  DB persistence only records *completed* sessions (best-effort, non-blocking).
- **User registration** — accounts exist only via Google OAuth or manually seeded `password_hash`.
  Self-service sign-up is not built yet, so no code ever writes `password_hash` and email/password
  login is effectively unusable despite the endpoint existing.
- **Attributed history depth** — teachers create classes and topic assignments, students join by
  code and play assignments free of credit charge, and the anonymized leaderboard ranks by best
  post-join score. But sessions only started recording their owner on 2026-07-16; earlier rows
  have a NULL `user_id` and cannot be attributed, so no teacher, history, or leaderboard view
  reflects games played before then.
- **Nursing records in transcripts** — the teacher/student transcript view shows the chat
  (`game_sessions.chat_messages`) but not the nurse's written record: that is still only held in
  `session_store` memory (`record.py`) and never persisted.
- **Localization** — Traditional Chinese only.
- **Native mobile** — web/browser only (responsive layout); no iOS/Android/desktop client.
