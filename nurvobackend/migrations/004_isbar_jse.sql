-- 004 — ISBAR + Jefferson empathy scoring, and keeping what the expert review needs.
--
-- Apply after 003, before deploying the backend that writes these:
--   psql "$PG_URL" -f migrations/004_isbar_jse.sql
--
-- Idempotent — safe to re-run.

-- New sessions are scored on two tracks (ISBAR record review, JSE empathy from the
-- dialogue) instead of the five legacy dimensions. Old rows keep their score_* values;
-- new rows leave them NULL and fill the JSONB columns. overall_score = ISBAR total.
ALTER TABLE public.score_results
    ADD COLUMN IF NOT EXISTS isbar_evaluation JSONB,
    ADD COLUMN IF NOT EXISTS jse_evaluation   JSONB,
    ADD COLUMN IF NOT EXISTS coaching_summary JSONB;

ALTER TABLE public.score_results
    ALTER COLUMN score_empathy            DROP NOT NULL,
    ALTER COLUMN score_guided_questioning DROP NOT NULL,
    ALTER COLUMN score_family_calming     DROP NOT NULL,
    ALTER COLUMN score_info_gathering     DROP NOT NULL,
    ALTER COLUMN score_response_fluency   DROP NOT NULL;

-- The nurse's free-text record: until now it lived only in memory, so the expert
-- handbook (which quotes it verbatim) could not be produced after the fact.
ALTER TABLE public.game_sessions
    ADD COLUMN IF NOT EXISTS patient_record TEXT;

-- Ward/bed, the triggering event and vitals — the baseline the ISBAR rubric's
-- anti-fabrication check compares the record against.
ALTER TABLE public.scenarios
    ADD COLUMN IF NOT EXISTS clinical_context JSONB;
