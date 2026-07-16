-- ============================================================
-- Nurvo PostgreSQL Schema  (完整版)
-- 使用方式：
--   Step 1 → 在 pgAdmin 連到預設 postgres 資料庫執行
--   Step 2 → 切換到 nurvo 資料庫後執行剩下所有 SQL
--   Step 3 → 依序套用 nurvobackend/migrations/*.sql（見 sysdoc/RUNBOOK.md）
--
-- 這個檔案描述的是「migration 之前」的基準 schema；之後的每一次結構變更
-- 都放在 nurvobackend/migrations/，不要再直接改這裡。
-- ============================================================


-- ====================
-- Step 1：建立資料庫
-- ====================
CREATE DATABASE nurvo;


-- ====================
-- Step 2：切到 nurvo 後執行
-- ====================
CREATE EXTENSION IF NOT EXISTS "uuid-ossp";


-- ────────────────────────────────────────────
-- 1. users
--    誰在使用系統
-- ────────────────────────────────────────────
CREATE TABLE IF NOT EXISTS users (
    id            UUID         PRIMARY KEY DEFAULT uuid_generate_v4(),
    email         VARCHAR(255) NOT NULL UNIQUE,
    name          VARCHAR(255),
    picture_url   VARCHAR(512),
    google_id     VARCHAR(255) UNIQUE,
    -- Google 帳號沒有密碼，所以可為 NULL；auth.py 把 NULL 視為「拒絕登入」。
    password_hash VARCHAR(255),
    credits       INT          NOT NULL DEFAULT 80,
    created_at    TIMESTAMPTZ  NOT NULL DEFAULT NOW(),
    last_login_at TIMESTAMPTZ
);
-- users.role 由 migrations/001_add_users_role.sql 加入。

CREATE INDEX IF NOT EXISTS idx_users_email     ON users (email);
CREATE INDEX IF NOT EXISTS idx_users_google_id ON users (google_id);


-- ────────────────────────────────────────────
-- 2. game_sessions
--    每一局遊戲的生命週期
-- ────────────────────────────────────────────
CREATE TABLE IF NOT EXISTS game_sessions (
    id                 UUID        PRIMARY KEY,
    -- 可為 NULL：舊架構留下的孤兒列還在，且 persist.py 對沒有 owner 的 session
    -- 會寫入 NULL。新的 session 一律帶真實 user_id（在 /scenario/generate 綁定）。
    user_id            UUID        REFERENCES users(id) ON DELETE CASCADE,
    difficulty         VARCHAR(10) NOT NULL CHECK (difficulty IN ('easy', 'medium', 'hard')),
    status             VARCHAR(20) NOT NULL DEFAULT 'briefing'
                           CHECK (status IN ('briefing','playing','recording','scoring','completed')),
    time_limit_seconds INT         NOT NULL DEFAULT 480,
    started_at         TIMESTAMPTZ,
    completed_at       TIMESTAMPTZ,
    created_at         TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    -- 整場對話存在這個 jsonb 欄位裡，不是獨立的資料表。
    chat_messages      JSONB       NOT NULL DEFAULT '[]'::jsonb
);

CREATE INDEX IF NOT EXISTS idx_game_sessions_user     ON game_sessions (user_id);
CREATE INDEX IF NOT EXISTS idx_game_sessions_status   ON game_sessions (status);
CREATE INDEX IF NOT EXISTS idx_game_sessions_created  ON game_sessions (created_at);


-- ────────────────────────────────────────────
-- 3. scenarios
--    AI 生成的情境（1:1 對應一局遊戲）
-- ────────────────────────────────────────────
CREATE TABLE IF NOT EXISTS scenarios (
    id                        UUID  PRIMARY KEY DEFAULT uuid_generate_v4(),
    session_id                UUID  NOT NULL UNIQUE REFERENCES game_sessions(id) ON DELETE CASCADE,

    -- 病患資料
    patient_name              VARCHAR(100) NOT NULL,
    patient_age               INT          NOT NULL,
    patient_gender            VARCHAR(10)  NOT NULL,
    patient_diagnosis         TEXT         NOT NULL,
    patient_medications       JSONB        NOT NULL DEFAULT '[]',
    patient_medical_history   JSONB        NOT NULL DEFAULT '[]',
    patient_allergies         JSONB        NOT NULL DEFAULT '[]',

    -- 疼痛細節
    pain_location             TEXT  NOT NULL,
    pain_severity             INT   NOT NULL,
    pain_type                 VARCHAR(100) NOT NULL,
    pain_duration             VARCHAR(100) NOT NULL,
    pain_onset                TEXT  NOT NULL,
    pain_aggravating_factors  JSONB NOT NULL DEFAULT '[]',
    pain_relieving_factors    JSONB NOT NULL DEFAULT '[]',
    pain_associated_symptoms  JSONB NOT NULL DEFAULT '[]',

    -- 情境設定
    communication_challenges  JSONB NOT NULL DEFAULT '[]',
    correct_answers           JSONB NOT NULL DEFAULT '{}',
    -- 沒有 background_image_url：這個欄位曾經宣告過但資料庫裡不存在，persist.py
    -- 也沒有寫入它。DALL·E 背景圖目前只存在記憶體（scenario_generator.py）。
    -- 若日後要持久化，用新的 migration 加回來。

    created_at                TIMESTAMPTZ NOT NULL DEFAULT NOW()
);


-- ────────────────────────────────────────────
-- 4. family_members
--    每個情境的 3 位家屬
-- ────────────────────────────────────────────
CREATE TABLE IF NOT EXISTS family_members (
    id                   UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    scenario_id          UUID NOT NULL REFERENCES scenarios(id) ON DELETE CASCADE,
    member_index         INT  NOT NULL CHECK (member_index IN (0, 1, 2)),
    name                 VARCHAR(100) NOT NULL,
    gender               VARCHAR(10)  NOT NULL,
    -- 欄位名是 relationship_role，不是 relationship：persist.py 是這樣寫的。
    relationship_role    VARCHAR(100) NOT NULL,
    personality          TEXT NOT NULL,
    emotional_state      TEXT NOT NULL,
    interjection_triggers JSONB NOT NULL DEFAULT '[]',

    UNIQUE (scenario_id, member_index)
);


-- 註：這裡原本宣告了 chat_messages 與 patient_records 兩張資料表，但沒有任何
-- 程式碼碰過它們，實際的資料庫裡也不存在，因此移除以免誤導。
--   * 對話紀錄 → game_sessions.chat_messages（jsonb 欄位，見上）
--   * 護理紀錄 → 目前只存在 session_store 的記憶體裡（record.py），未持久化


-- ────────────────────────────────────────────
-- 5. score_results
--    AI 評分結果
-- ────────────────────────────────────────────
CREATE TABLE IF NOT EXISTS score_results (
    id                       UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    session_id               UUID NOT NULL UNIQUE REFERENCES game_sessions(id) ON DELETE CASCADE,

    overall_score            INT         NOT NULL,
    level_label              VARCHAR(50) NOT NULL,

    -- 五大評分維度
    score_empathy            INT NOT NULL,
    score_guided_questioning INT NOT NULL,
    score_family_calming     INT NOT NULL,
    score_info_gathering     INT NOT NULL,
    score_response_fluency   INT NOT NULL,

    -- 文字回饋與關鍵時刻（陣列直接存 JSONB）
    strengths                JSONB NOT NULL DEFAULT '[]',
    improvements             JSONB NOT NULL DEFAULT '[]',
    key_moments              JSONB NOT NULL DEFAULT '[]',

    evaluated_at             TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_score_results_session ON score_results (session_id);
CREATE INDEX IF NOT EXISTS idx_score_results_score   ON score_results (overall_score);


-- ────────────────────────────────────────────
-- 6. classes / class_members
--    由 migrations/002_add_classes.sql 加入
--    班級由一位教師擁有；學生用 invite_code 加入（可多班）。
--    class_members.joined_at 是授權邊界：教師只看得到學生入班後的局。
-- ────────────────────────────────────────────


-- ────────────────────────────────────────────
-- 7. assignments + game_sessions.assignment_id
--    由 migrations/003_add_assignments.sql 加入
--    教師指派主題作業給班級；學生做作業時 AI 依主題生成、且不扣點。
--    game_sessions.assignment_id 標記某局屬於哪個作業（NULL = 自由練習）。
-- ────────────────────────────────────────────
