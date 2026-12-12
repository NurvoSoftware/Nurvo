-- 005 — an optional description on a class.
--
-- Apply after 004, before deploying the backend that reads it:
--   psql "$PG_URL" -f migrations/005_add_class_description.sql
--
-- Idempotent — safe to re-run.

-- Free text the teacher writes when creating the class (which course, which group).
-- Nullable: existing classes have none, and a teacher may leave it blank. The 500-char
-- limit lives in the API model, not here, so it can change without another migration.
ALTER TABLE public.classes
    ADD COLUMN IF NOT EXISTS description TEXT;
