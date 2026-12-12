## Decisions

**Rubric text is the researcher's, verbatim.** The system prompt in `prompts/scoring.py` is copied
from「把給期閎的 AI 評分 System Prompt（JSON Schema）1208」. Expert validity is measured against
that exact definition; paraphrasing it would invalidate the study.

**Server recomputes totals; Pydantic bounds every score.** ISBAR items 0–20, JSE items 1–5. An
out-of-range or malformed response is a 502 (same as today) rather than a silently clamped number —
a clamped score would be a fabricated data point in the study.

**`overall_score` = ISBAR total.** Teacher leaderboard / completion queries read only
`overall_score`, so they keep working unchanged. JSE is never summed into it (the researcher asked
for the two tracks to stay separate).

**Storage: three JSONB columns on `score_results`** (`isbar_evaluation`, `jse_evaluation`,
`coaching_summary`). Shape may still change after expert review; JSONB avoids another migration.
Legacy `score_*` columns become nullable; a row is "new format" iff `isbar_evaluation IS NOT NULL`.

**Clinical context lives in one nested model** (`Scenario.clinical_context`), stored as
`scenarios.clinical_context JSONB`. It is required for new scenarios; persisted sessions from before
have NULL.

**Persist is awaited** in `/score/evaluate`. It never raises, but fire-and-forget tasks without a
strong reference can be garbage-collected, and research data must not vanish silently.

**Export authorisation reuses the joined_at boundary** from `routers/sessions.py`: a teacher may
export a session only if its owner joined one of the teacher's classes before playing it; admin may
export any. Unauthorised ids → 404 for the whole request.

**Word generation with python-docx**, ported from the researcher's generator script, so layout
matches the 1208 handbook. Alternative — fill a .docx template — rejected: Part B repeats per session
with variable-length dialogue, which templates handle poorly.

## Open (tracked in Notion)
- Whether showing vitals nudges students into "treatment" beyond communication scope.
- Blind-review procedure (hide-AI toggle is provided either way).
