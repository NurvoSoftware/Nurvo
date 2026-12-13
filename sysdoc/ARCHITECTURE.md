# Architecture Decisions

<!-- One entry per significant architectural choice. Newest at the top.
     Purpose: explain WHY the system is shaped this way, not what it does.
     Future-you (and teammates) will thank present-you for writing this. -->

> These entries were reconstructed from the codebase and git history on 2026-06-08 as the
> initial system record, not authored at decision time — dates are approximate to the commits
> that introduced each choice. Refine when the original authors confirm details.

## 2026-12-14 — A sentence to several people is one message: recorded once, read per person

**Context:** The nurse can address the patient and relatives together (tab buttons combine,
`@全部`). The client sent the sentence once per target, so the server stored it N times: the
transcript, the class exports and the grader all saw it repeated.

**Decision:** The client sends one `nurse_message` with a `targets` list. The server stores the
sentence once, then, in a fixed order (patient, relative 1–3), runs the existing single-target
step for each: read the sentence for that person's family-emotion effect, then reply. Every
reading uses the conversation before the sentence; every reply sees the replies before it. A
failed reply is reported for that person only and its reading does not count. The family
interjection check runs only for a sentence to the patient alone.

**Alternatives considered:**
- One reading for the whole sentence — cheaper, but the owner wants each addressed person to
  react on their own (2026-12-14).
- Replies in parallel — faster, but relatives could not respond to each other.

**Consequences:**
- A group sentence still costs one reading and one reply per person, as before.
- Sessions recorded before this change keep their repeated lines.
- The single `target` field is still accepted, so older clients and scripts keep working.

## 2026-12-13 — Acceptance site on Vercel: both halves in one project, state still in memory

**Context:** The customer needed a public address to check the real product (AI replies,
grading, class data). The only hosted site was a separate frontend-only copy with fake data
that had drifted from this repository.

**Decision:** Deploy this repository as two Vercel services in one project (`vercel.json`):
the Vite build and the FastAPI app, with `/api/*` routed to the backend. The SPA already calls
same-origin `/api` for HTTP and WebSocket, so no application code changed. A new Postgres
(Neon) holds only test accounts. Live game state stays in process memory.

**Alternatives considered:**
- Frontend on Vercel, backend on a separate host — steadier backend (one long-lived process),
  but a second platform and cross-origin setup for a short-lived check.
- Move live sessions to a shared store first — the right fix for real use, but a larger
  change with its own spec; it would have delayed the check by more than the check is worth.
- Keep updating the fake-data copy — no AI cost, but it cannot show what the customer is
  buying and has to be re-synced by hand.

**Consequences:**
- One address, no CORS, same headers as nginx (repeated in `vercel.json` — two copies to keep
  in step).
- The platform contradicts the in-memory session store: a second instance, a recycled
  instance or the 300 s WebSocket limit can lose a game. It held for single-player checks;
  it is not a production target (see RUNBOOK → Vercel acceptance site).
- Vercel runs Python 3.12 and unpinned dependencies; Docker and CI run 3.11.
- Revisit when: a class must use it at once, or it is needed past a short acceptance period —
  then live sessions go to a shared store or the backend moves to a single long-lived host.

## 2026-12-12 — Family emotion: a model reads the behaviour, code decides the effect

**Context:** Whether a relative calmed down was left to the NPC model re-reading the transcript
under two lines of prompt. The same nurse wording calmed the family in one game and not the
next, nothing could be logged or tested, and the reaction had no link to the Jefferson (JSE)
factors the session is graded on.

**Decision:** Each relative has a 0–10 emotion score in the in-memory session (start 4/6/8 by
difficulty; every two points is one of five levels). For each nurse sentence a small-model call
(temperature 0, JSON) labels the three JSE factors positive / negative / none, using indicator
lines quoted from the researcher's scoring rubric — a test fails if a quoted line is no longer in
`SCORING_SYSTEM_PROMPT`. Code then does the arithmetic: one point per factor, summed. Said to a
relative, the sum moves that relative; said to the patient, only a net-negative sum moves
anyone (everyone). The level is appended to the stored family prompt at call time and sets the
interjection gap (level 1 never interjects, 4–5 after one sentence); the candidate is the first
relative in round-robin order whose own gap has passed, so a calm one never holds back an
agitated one. A failed reading moves nobody, logs a warning and is traced as `reading=failed`;
the call has an 8 s hard limit and no SDK retries. A sentence counts only once its reply
exists — if the reply fails the scores are left (or put back) as they were, so a resend is not
counted twice.
`FAMILY_EMOTION_ENABLED=false` leaves the score list empty, and every new path keys on that.

**Alternatives considered:**
- Let the NPC model report its own emotion with each reply — rejected: the actor grading itself
  drifts toward calming down, and relatives would not update when the nurse talks to the patient.
- Feed the per-sentence reading into the JSE grade — rejected: the grade must come only from the
  researcher's rubric prompt; a second scorer would need its own validity work.
- Prompt-only change — rejected: still unlogged and untestable.

**Consequences:**
- One extra small-model call per nurse sentence; a relative's reply waits for it (the patient's
  does not — the reading runs alongside).
- The mapping from behaviour to effect is deterministic and unit-tested; the reading itself is
  not, and judges one sentence at a time, so rubric triggers about the whole conversation
  ("全程只用封閉式問句") are only approximated.
- Start scores, equal factor weights and gaps are engineering numbers, not part of the JSE scale;
  they sit together in `services/family_emotion.py` for tuning with the researcher.
- Revisit if: the researcher wants unequal weights, the score should be shown or stored, or
  reading cost/latency becomes noticeable.

## 2026-12-12 — Class exports are built per request, in memory, from one class-scoped route

**Context:** Teachers need a gradebook and transcripts; the study needs the researcher's expert
validity handbook (Word, 1208 layout) generated from real sessions instead of assembled by hand.

**Decision:** One route, `POST /api/classes/{id}/export`, takes a `kind` and the ticked session
ids and returns the file. `services/export_data.py` runs a single query that applies the same
rule as the roster views (member of this class, completed, created at or after `joined_at`); if
any requested id falls outside it the whole request is a 404. The builders (`python-docx`,
`openpyxl`) are pure functions from that data to bytes, run via `asyncio.to_thread`. The handbook
layout is a port of the researcher's own generator script, so its fixed text lives in
`handbook_export.py`. Word exports are capped at 30 sessions per request.

**Alternatives considered:**
- Per-session export routes zipped by the client — rejected: the handbook is one document, and
  authorising N requests separately invites a partial result.
- Trimming invisible ids and exporting the rest — rejected: the response would reveal which ids
  exist, and an expert handbook silently missing a case is worse than an error.
- CSV gradebook, no new dependency — rejected: Chinese CSV opens garbled in Excel without a BOM
  dance, and string cells need to be typed as text to stop formula injection anyway.
- A background job with a download link — rejected for now: nothing here takes long enough.

**Consequences:**
- Two new backend dependencies; the backend will not import without them.
- A document lives wholly in memory while it is built; the cap bounds that for Word. The
  gradebook is bounded only by class size, and its query is the shared one — it loads each
  session's transcript and record even though the sheet does not use them.
- Stored text is cleaned of characters XML cannot carry before it is written; otherwise one
  pasted control character made a session unexportable (both libraries raise on them).
- The handbook orders cases by session id, not by the query's name order, so 受測者 A/B/C cannot
  be read back off a roster. The researcher cannot choose the case order.
- The handbook's wording is duplicated from the researcher's script. If the rubric text changes
  there, `_PART_A_ROWS` and the cover letter must be changed here by hand.
- Revisit if: classes grow to thousands of sessions (narrow the gradebook query, then stream or
  queue it), the study wants to pick the case order, or admins
  need an export screen (the route already allows them; only the teacher page has the UI).

## 2026-12-09 — Scoring replaced by the researcher's ISBAR + Jefferson empathy rubric

**Context:** A nursing researcher is validating the AI scorer against clinical experts
(the 1208 expert-validity handbook). That needs her exact rubric, reproducible scores, and the
student's record text kept after the game — none of which the five-dimension scorer gave.

**Decision:** The scoring system prompt is her text verbatim (`prompts/scoring.py`); the user
message is three labelled blocks (scenario facts incl. bed/vitals, full dialogue, record). Two
tracks are stored separately as JSONB (`isbar_evaluation`, `jse_evaluation`, `coaching_summary`)
and never blended; `overall_score` is the ISBAR total so leaderboards and assignment progress
are untouched. temperature 0.15 + JSON mode; Pydantic range-checks every item and **recomputes
the totals** — an out-of-range or missing track is a 502, not a clamped score, because a
silently "fixed" number would be a fabricated data point in the study. Scenarios gained a
`clinical_context` (bed, event, vitals) because the rubric's I and A items check against it.
Persist is now awaited so the row exists when history or the export reads it. Legacy rows keep
`score_*` / `sbar_analysis` and their old report layout.

**Alternative considered:** Keeping both scorers behind a flag — rejected: two report layouts
and two prompts to maintain indefinitely, and the paying school uses the same deployment either
way (they must be told before this ships).

## 2026-10-31 — Per-game credits switched off; kept on branch `feat/credits`

**Context:** The credits mechanism (80 on sign-up, 30 per generated scenario, 402 when short) is
not wanted for now and should be reviewable on its own.

**Decision:** Removed the deduction, the 402, the credit badge/modals and `credits` /
`credits_remaining` from API responses. The `users.credits` column is left in place (it has a
default), so no migration is needed and re-enabling is a pure code change: branch `feat/credits`
re-applies exactly this removal in reverse.

**Alternative considered:** Dropping the column — rejected: irreversible on production data and
unnecessary for turning the feature off.

## 2026-10-31 — SBAR review folded into the existing scoring call; stored as one JSONB column

**Context:** Students should see how their patient record holds up against SBAR, and revisit last
session's weak spots before the next run.

**Decision:** The existing GPT-4o scoring prompt also returns `sbar_analysis`; it is validated with
Pydantic (`Literal` ratings) and a malformed block becomes `None` rather than failing the score. It
does not affect the weighted score. Persisted as nullable `score_results.sbar_analysis JSONB`;
`GET /api/score/latest` reads it back. The cookbook "seen" flag lives in `localStorage`.

**Alternatives considered:**
- Separate LLM call for SBAR — rejected: extra latency and cost on the critical score path.
- Four `sbar_*` columns — rejected: the shape may still change; JSONB avoids further migrations.
- `users.onboarded_at` for the cookbook prompt — rejected for now: a non-mandatory hint does not
  justify a migration; cost is that it re-appears on a new browser.

## 2026-07-16 — Assignments: no-charge play gated by membership, not a client flag

**Context:** Teachers assign homework; assigned play must not cost credits, while free practice
still does. The tempting shortcut — a client `is_homework` flag — is a free-game exploit for
anyone with devtools.

**Decision:** An assignment carries a topic + difficulty. `/generate` takes an optional
`assignment_id` and, before skipping payment, verifies server-side that the caller is a member of
the assignment's class (a join on `class_members`). Only then does it skip the credit deduction
and steer the scenario by the assignment's topic. A non-member or unknown assignment is 404 and
takes no credits. Scenarios remain AI-generated per play (steered by topic), not pre-stored, so
students in one assignment get related-but-distinct scenarios.

**Alternatives considered:**
- Client sends `is_homework` / `free: true` — rejected: unforgeable membership in the DB is the
  only trustworthy signal; a request flag is attacker-controlled.
- Pre-generate one fixed scenario per assignment so the whole class plays the identical case —
  rejected for now: it would rework the generate/persist flow (scenarios aren't stored ahead of
  play) for a fairness gain the topic approach mostly delivers. Revisit if identical-case grading
  is needed.

**Consequences:**
- `game_sessions.assignment_id` (nullable, ON DELETE SET NULL) records which assignment a session
  fulfilled; deleting an assignment keeps the sessions and scores.
- The leaderboard and completion views build on the same `joined_at` boundary as the phase-2
  teacher views — best score is over post-join completed sessions.
- The membership check reuses `class_members`, so nothing new was needed to enforce it; the seam
  was already there from phase 2.

## 2026-07-16 — Classes: joined_at is the teacher's visibility boundary

**Context:** Teachers need to see their students' practice, but students also do free practice
they pay for themselves, and a student can be in several classes. The question is which of a
student's sessions a teacher may see.

**Decision:** `class_members(class_id, user_id, joined_at)` as a many-to-many table. `joined_at`
is an authorization boundary, not just metadata: every teacher-facing query filters
`game_sessions.created_at >= joined_at`, so a teacher sees a student's games only from when they
joined — including that student's free practice, but nothing from before. The transcript
endpoint resolves both access paths in one WHERE (caller owns the session, or teaches a class its
owner joined before playing it) and 404s otherwise.

**Alternatives considered:**
- Teacher sees all of a student's sessions — rejected: exposes practice a student did before ever
  meeting this teacher, a privacy leak.
- `users.class_id` single column — rejected: a student is in many classes; membership is a
  relationship, not a user attribute (the same capability-vs-relationship split as roles).
- Join is ON CONFLICT DO NOTHING rather than updating joined_at — chosen so re-submitting a code
  can't push joined_at forward and hide sessions. There is no "leave" yet; re-join semantics wait
  for one.

**Consequences:**
- Ownership failures (another teacher's class, a transcript you don't teach) return 404, not 403,
  matching the phase-1 rule: "this exists but isn't yours" is a fact worth withholding.
- The boundary is enforced in SQL, so it holds regardless of what the client requests; it is
  covered by integration tests against a real DB (a session before joining and one after).
- Homework will hang off this: an assignment references a class, and "assigned homework doesn't
  cost credits" must be verified server-side against class membership, never a client flag.

## 2026-07-16 — User roles as a single column, read from the DB per request

**Context:** Teacher and student surfaces are being added while the existing B2C client must not
change. Nothing in the stack had any notion of role.

**Decision:** One `users.role` column, `NOT NULL DEFAULT 'user'`, `CHECK IN ('user', 'student',
'teacher', 'admin')`. Existing accounts become `'user'` — the B2C client — with no data
migration. `get_current_user` reads the role from the database on every request; `require_role(*roles)`
in `routers/deps.py` is the only authorization primitive, returning 403.

**Alternatives considered:**
- Nullable role for B2C users (the initial ask) — rejected: `WHERE role != 'teacher'` silently
  drops every NULL row, and that bug raises nothing, returns plausible results, and survives
  review. Since PG 11 `ADD COLUMN NOT NULL DEFAULT <const>` is metadata-only, both options were
  free, so semantics decided it.
- Role as a JWT claim — rejected: `deps.py` already queries `users` every request, so the claim
  buys no performance, while tokens live `JWT_EXPIRE_DAYS` (7) with no refresh or revocation
  path. A demoted teacher would keep their access for a week; the only remedy would be rotating
  `JWT_SECRET_KEY`, logging out every user on the platform.
- PG enum type — rejected: values can never be removed and asyncpg returns a `str` regardless.
- `roles` lookup table — rejected: a JOIN on the hottest path for four values that never change.

**Consequences:**
- Role changes take effect on the next page load; there is no cache to invalidate, because
  `authStore` never persists the user and re-fetches `/api/auth/me` every load.
- `auth.py` needed no changes at all — `/auth/me` returns `current_user` verbatim.
- Role is a **capability** (may this user open a class?), not group membership. Class membership
  belongs in its own table, so one role column survives the class/homework phases: a student in
  three classes is one `users` row and three `class_members` rows.
- Migrations must be applied before the backend that reads them deploys, or every authenticated
  request 500s and `fetchMe()` turns that into a silent logout. See `sysdoc/RUNBOOK.md`.
- The frontend router guard is UX only. `authStore.user.role` is client state; `require_role` on
  the backend is the boundary that holds.

## 2026-07-16 — Session ownership captured at generate time, not scoring time

**Context:** `persist.py` wrote a literal `None` into `game_sessions.user_id`, so completed games
were never linked to the nurse who played them. Every planned per-user query — score history,
class leaderboards, homework completion — joins that column and returned nothing.

**Decision:** `GameSession` carries a `user_id`, set from `current_user` in
`POST /api/scenario/generate` and read by `persist.py`. Identity rides the in-memory session
object through the whole flow.

**Alternatives considered:**
- Authenticate `/score/evaluate` and take identity there — rejected as *less* correct, not just
  bigger: the authoritative owner is whoever paid 30 credits at `/generate`. Reading identity at
  scoring time would let another logged-in user POST a session id and claim someone else's game.
- INSERT the row at `/generate` with `status='briefing'` and let `persist.py` upsert it — this is
  the pre-6/11 architecture, and the old dump shows its cost: 97 of 155 rows were orphaned
  `briefing` records. Also adds a DB write to the hot path.

**Consequences:**
- Sessions completed before this fix cannot be back-filled; per-user history starts here.
- `game_sessions.user_id` stays nullable while those legacy NULL rows exist. Tighten it to
  NOT NULL once they are cleaned up.
- `persist.py`'s `except` now uses `log.exception`. The previous `log.error` hid the traceback,
  which is why this survived from the module's first commit — worth remembering that the
  best-effort persistence decision below is only safe if failures are actually visible.

## 2026-06-20 — Baseline HTTP security headers (per-layer) + self-hosted font

**Context:** An HCL AppScan scan of the production deployment flagged 11 issues, mostly missing
HTTP security headers (CSP, X-Content-Type-Options, Referrer-Policy, COOP/COEP/CORP, HSTS), a
missing Subresource Integrity on the Google Fonts `<link>`, and a cacheable sensitive response.
(`openspec/changes/harden-web-security`.)

**Decision:** Emit the baseline headers from **two layers by response owner** — nginx adds them
on the static SPA (`location /` only), and a FastAPI `SecurityHeadersMiddleware` adds them on
every `/api/*` response (plus `Cache-Control: no-store`). Headers are deliberately *not* set at
nginx `server` level so proxied `/api/*` responses aren't double-headed. The Inter font is
**self-hosted** via `@fontsource/inter` (imported in `main.ts`) instead of the Google CDN —
because the Google Fonts CSS varies by User-Agent, a pinned SRI hash is unreliable; self-hosting
removes the third-party dependency entirely and makes the font same-origin.

**Alternatives considered:**
- Single `server`-level nginx header block — rejected: duplicates headers on proxied API responses.
- SRI hash on the Google Fonts link — rejected: UA-dependent CSS makes the hash fragile (proven:
  two UAs → two hashes).
- `COEP: require-corp` (the scanner's recommendation) — rejected for `credentialless`, which still
  satisfies the finding but doesn't block cross-origin subresources (e.g. remote DALL·E images).

**Consequences:**
- Headers are portable — they survive whatever edge fronts the app (our nginx, the production
  IIS/ARR, or Vite in dev), since the API ones live in the app itself.
- CSP keeps `style-src 'unsafe-inline'` (Vue/PrimeVue inject runtime styles); `script-src 'self'`
  (no `unsafe-inline`/`eval`) is the part that matters for XSS.
- Two infra-only findings (#1 force-HTTPS, #6 Spring Actuator) are operator tasks, not in this repo
  (see RUNBOOK). Interactive CSP/COEP smoke is pending the local auth/DB env fix.

## 2026-06-11 — JWT auth with Google OAuth + email/password; token in URL hash

**Context:** The game needs to know who is playing (for session persistence and future progress
tracking). We wanted to support Google Sign-In as the primary method but also email/password for
accounts without Google. The login page should be a dedicated route, not a direct browser
redirect to Google.

**Decision:** All auth entry points (`startGame()`, NavBar button, route guard) push to `/login`,
a dedicated page where the user chooses their method. Google OAuth uses the authorization code
flow (server-side exchange in FastAPI, never exposes the secret to the browser). The resulting
JWT is passed back to the SPA in the URL hash (`#token=...`) rather than a query param so it is
never sent to any server in a request log. `AuthCallbackView` reads the hash, moves the token to
`localStorage`, and navigates to the original destination.

**Alternatives considered:**
- HttpOnly cookie instead of localStorage JWT — better CSRF protection, but requires a
  same-origin setup; deferred to post-MVP when deployment domain is settled.
- Redirect directly to Google on first protected-route access — rejected: no room to add
  email/password or future methods without another refactor.

**Consequences:**
- Single `/login` page is the universal auth wall; adding new login methods only touches that
  one view and the backend auth router.
- JWT in `localStorage` is accessible to JavaScript (XSS risk) — acceptable for MVP, revisit
  when the security hardening spec (`openspec/changes/harden-web-security`) ships.

## 2026-06-11 — Best-effort async DB persistence for completed sessions

**Context:** Sessions are in-memory; if the backend restarts, all history is lost. We want
completed sessions written to Postgres without blocking the score API response.

**Decision:** After `POST /api/score/evaluate` finishes, `asyncio.create_task()` fires
`persist.save_completed_session()` in the background. The API returns the scorecard immediately;
the DB write happens asynchronously. `save_completed_session` wraps everything in a single
try/except — if it fails, the user's scorecard is still returned and an error is logged.

**Alternatives considered:**
- Blocking DB write before returning — rejected: adds latency to the critical score response path.
- Queue (e.g. Redis) — rejected: operational overhead before persistence is even proven useful.

**Consequences:**
- Score API stays fast; DB write failures are silent to the user.
- A crash immediately after score evaluation can lose the session record — acceptable at MVP scale.
- Revisit when: sessions must be reliably queryable (progress history, analytics).

## 2026-06-08 — Removed digiRunner; frontend talks to FastAPI directly

**Context:** Every request used to route Browser → nginx → digiRunner → FastAPI. The gateway's
features (runtime routing, admin console, H2-persisted config) were not actually used, and the
extra hop made local dev and deployment more cumbersome — a gateway had to run on `:31080`, the
WebSocket handshake was order-dependent, and the default admin creds were a standing risk.

**Decision:** Drop the digiRunner service entirely. The frontend nginx now reverse-proxies
`/api/*` (REST) and `/api/chat/{session_id}` (WebSocket) straight to FastAPI at `backend:8000`.
Chat uses the existing path-based WebSocket endpoint (`session_id` in the URL); the gateway-only
`/api/chat/ws` endpoint and its `session_join` handshake were deleted.

**Alternatives considered:**
- Keep digiRunner but simplify its config — rejected: still an unused moving part plus dev/ops overhead.
- Minimal repoint (keep `/website` naming pointed at the backend) — rejected: leaves confusing
  gateway-shaped leftovers in code and docs.

**Consequences:**
- Simpler dev (just backend + Vite) and deploy (two containers, no H2 volume, no admin console).
- Lost gateway capabilities (edge rate-limiting, runtime route edits) — none were in use.
- Revisit if: a real edge need returns (auth at the gateway, multi-service routing) — reintroduce one then.

## ~2026 — In-memory session store (MVP)

**Context:** The MVP needed to ship the game loop fast without committing to a schema.

**Decision:** Store `GameSession` objects in a plain in-process dict
(`nurvobackend/session_store.py`). No database, no ORM, no migrations.

**Alternatives considered:**
- Postgres/Supabase from day one — rejected for MVP: schema churn cost while the model is
  still moving.
- Redis — rejected: adds an operational dependency before persistence is actually required.

**Consequences:**
- Makes iteration trivial; zero DB ops.
- Sessions are **lost on backend restart** and **cannot scale horizontally** (state is per
  process). Acceptable only for single-instance MVP.
- Revisit when: progress history or multi-instance deploy needs *live* sessions in a shared store.
  (Auth/accounts and completed-session persistence already arrived on **Postgres** — see the two
  2026-06-11 ADRs above — not the Supabase originally imagined here.)

## ~2026 — Async DALL·E background generation with client polling

**Context:** DALL·E 3 image generation is slow (tens of seconds) and would block scenario
generation if done inline.

**Decision:** Generate the scenario immediately and return it; kick off the ward background
image as a separate async task. The frontend polls `GET /api/scenario/{id}/background` until
status flips from `pending` to `ready`.

**Alternatives considered:**
- Inline/blocking generation — rejected: long request, timeout risk, blank screen.
- Push via WebSocket — rejected: the WS channel is for the chat session; polling is simpler
  for a one-shot asset.

**Consequences:**
- Briefing renders fast; the background fills in shortly after.
- Adds a small polling loop on the client; the image may be briefly absent.
- Revisit if: more async assets appear (then a generic job/notification channel beats per-asset
  polling).
- 2026-12-13: DALL·E 3 was retired by OpenAI (2026-05-12); the model is now
  `gpt-image-2.6-flare`. The flow above is unchanged, but GPT image models return the image
  itself instead of a hosted URL, so the poll response now carries a compressed-JPEG data URL
  (the frontend already displayed whatever string it was given).

## ~2026 — Gender-aware ElevenLabs voice selection with fallback chain

**Context:** Patient and the three family members should sound distinct and gender-consistent
with the generated scenario, but not every voice ID is always configured.

**Decision:** Resolve each NPC's voice through a layered fallback in `config.py` +
`tts_service.py`: role+gender-specific ID → role legacy ID → patient default. TTS uses
`eleven_flash_v2_5` (low latency); audio is base64-streamed over the chat WebSocket after the
text reply.

**Alternatives considered:**
- A single shared voice — rejected: NPCs indistinguishable, breaks immersion.
- Hard-failing when a specific voice ID is missing — rejected: brittle; graceful degradation
  preferred.

**Consequences:**
- Robust to partial voice configuration; never crashes on a missing ID.
- Many env vars (patient male/female + 3 families × male/female + legacy defaults).
- Revisit if: voice catalog or roles change, or a different TTS provider is adopted.

## ~2026 — Proactive (idle-triggered) NPC speech

**Context:** Silence when the nurse hesitates feels unnatural and gives no training pressure.

**Decision:** When the nurse is idle past a threshold, an NPC speaks unprompted. Thresholds
shorten with a "streak" (`PROACTIVE_IDLE_THRESHOLDS=25,20,15`), gated by a cooldown
(`PROACTIVE_COOLDOWN_SECONDS`) and suppressed near the end of the game
(`PROACTIVE_ENDGAME_GUARD_SECONDS`). Toggleable via `PROACTIVE_ENABLED`. Activity signals
(typing/audio/reconnect) reset idle tracking; `RECONNECT_GRACE_SECONDS` tolerates brief drops.

**Alternatives considered:**
- No proactive speech — rejected: static, less realistic.
- Fixed-interval prompts — rejected: ignores nurse activity and game phase; feels robotic.

**Consequences:**
- More lifelike, pressure-aware NPCs; fully tunable via env.
- More conversation-engine state (idle timers, streak, cooldown, endgame guard) to reason about.
- Revisit if: pacing complaints arise, or the timing logic needs per-difficulty tuning.
