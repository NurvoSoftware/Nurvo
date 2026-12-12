-- 003 — assignments, and the link from a game session to the assignment it fulfils.
--
-- Apply after 002, before deploying the backend that reads these:
--   psql "$PG_URL" -f migrations/003_add_assignments.sql
--
-- Idempotent — safe to re-run.

-- A teacher assigns a topic + difficulty to a class. The AI generates a scenario
-- around the topic when a student plays it, so students get related-but-distinct
-- scenarios rather than an identical one. due_at is optional (nullable): a passed
-- due date is shown as overdue but does not block submission.
CREATE TABLE IF NOT EXISTS public.assignments (
    id         UUID         PRIMARY KEY DEFAULT public.uuid_generate_v4(),
    class_id   UUID         NOT NULL REFERENCES public.classes(id) ON DELETE CASCADE,
    title      VARCHAR(200) NOT NULL,
    topic      TEXT         NOT NULL,
    difficulty VARCHAR(10)  NOT NULL CHECK (difficulty IN ('easy', 'medium', 'hard')),
    due_at     TIMESTAMPTZ,
    created_at TIMESTAMPTZ  NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_assignments_class ON public.assignments (class_id);

-- Which assignment a session fulfils, if any. NULL = free practice (which costs
-- credits; assignment-driven play does not). ON DELETE SET NULL: deleting an
-- assignment must not erase a student's completed sessions or their scores — the
-- session simply stops pointing at the assignment.
ALTER TABLE public.game_sessions
    ADD COLUMN IF NOT EXISTS assignment_id UUID REFERENCES public.assignments(id) ON DELETE SET NULL;

CREATE INDEX IF NOT EXISTS idx_game_sessions_assignment ON public.game_sessions (assignment_id);
