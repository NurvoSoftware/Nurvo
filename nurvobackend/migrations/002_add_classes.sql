-- 002 — classes and their members.
--
-- Apply after 001, before deploying the backend that reads these tables:
--   psql "$PG_URL" -f migrations/002_add_classes.sql
--
-- Idempotent — safe to re-run.

-- A class owned by one teacher. invite_code is how students join; it never
-- expires and the teacher can regenerate it (which invalidates the old one).
CREATE TABLE IF NOT EXISTS public.classes (
    id          UUID         PRIMARY KEY DEFAULT public.uuid_generate_v4(),
    teacher_id  UUID         NOT NULL REFERENCES public.users(id) ON DELETE CASCADE,
    name        VARCHAR(100) NOT NULL,
    invite_code VARCHAR(16)  NOT NULL UNIQUE,
    created_at  TIMESTAMPTZ  NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_classes_teacher ON public.classes (teacher_id);

-- Membership is many-to-many: a student can be in several classes at once.
--
-- joined_at is an authorization boundary, not just metadata. A teacher may view
-- a student's games only from joined_at onward (game_sessions.created_at >=
-- joined_at), so practice a student did before joining stays private. Joining is
-- ON CONFLICT DO NOTHING, so re-submitting the code keeps the original joined_at
-- rather than pushing it forward and hiding sessions. There is no "leave" yet;
-- define re-join semantics when one is added.
CREATE TABLE IF NOT EXISTS public.class_members (
    class_id  UUID        NOT NULL REFERENCES public.classes(id) ON DELETE CASCADE,
    user_id   UUID        NOT NULL REFERENCES public.users(id)  ON DELETE CASCADE,
    joined_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    PRIMARY KEY (class_id, user_id)
);

CREATE INDEX IF NOT EXISTS idx_class_members_user ON public.class_members (user_id);
