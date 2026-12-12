-- 001 — user roles, and the password_hash column the code already expects.
--
-- Apply BEFORE deploying the backend that reads users.role:
--   psql "$PG_URL" -f migrations/001_add_users_role.sql
--
-- Deploying the backend first would make every authenticated request 500 on an
-- UndefinedColumnError, which /auth/me turns into a silent logout for every user.
-- The reverse order is safe: existing queries all use explicit column lists, so a
-- new column is invisible to the running backend.
--
-- Idempotent — safe to re-run.

-- role: capability, not group membership. Class membership will live in its own
-- table, so a user is one role and many classes.
--
-- Existing rows become 'user' (一般用戶 — the B2C client), whose behaviour must not
-- change. NOT NULL rather than nullable so that `WHERE role != 'teacher'` cannot
-- silently drop every B2C user through NULL's three-valued logic. On PG 11+ this
-- is a metadata-only change: no table rewrite regardless of table size.
ALTER TABLE public.users
    ADD COLUMN IF NOT EXISTS role VARCHAR(20) NOT NULL DEFAULT 'user';

-- Named explicitly so the DROP is reliable, which is what keeps this file
-- re-runnable if a role is ever added.
ALTER TABLE public.users
    DROP CONSTRAINT IF EXISTS users_role_check;

ALTER TABLE public.users
    ADD CONSTRAINT users_role_check
    CHECK (role IN ('user', 'student', 'teacher', 'admin'));

-- password_hash: routers/auth.py has always SELECTed this column for POST
-- /auth/login, but it is absent from the database — so email/password login
-- raises UndefinedColumnError and 500s. Nullable: Google-only accounts have no
-- password, and auth.py already treats a null hash as "reject with 401".
ALTER TABLE public.users
    ADD COLUMN IF NOT EXISTS password_hash VARCHAR(255);
