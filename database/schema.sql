-- ===========================================================================
-- APP YOURSELF :: relational schema (SQLite 3)
-- Every statement is idempotent so the app can call it on every start-up.
-- ===========================================================================

PRAGMA foreign_keys = ON;

-- 1. users -----------------------------------------------------------------
CREATE TABLE IF NOT EXISTS users (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    username      TEXT    NOT NULL UNIQUE COLLATE NOCASE,
    email         TEXT    NOT NULL UNIQUE COLLATE NOCASE,
    password_hash TEXT    NOT NULL,
    created_at    TEXT    NOT NULL,
    last_login    TEXT
);

-- 2. user_profiles ---------------------------------------------------------
-- answers_json keeps the full questionnaire (the knowledge source of the
-- agent); the other columns are denormalised for fast display and querying.
CREATE TABLE IF NOT EXISTS user_profiles (
    id                   INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id              INTEGER NOT NULL UNIQUE,
    display_name         TEXT    NOT NULL,
    age_range            TEXT,
    communication_style  TEXT,
    personality_tags     TEXT,
    work_environment     TEXT,
    motivation           TEXT,
    answers_json         TEXT    NOT NULL,
    created_at           TEXT    NOT NULL,
    updated_at           TEXT    NOT NULL,
    FOREIGN KEY (user_id) REFERENCES users (id) ON DELETE CASCADE
);

-- 3. personality_scores ----------------------------------------------------
CREATE TABLE IF NOT EXISTS personality_scores (
    id                 INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id            INTEGER NOT NULL,
    measured_at        TEXT    NOT NULL,
    extraversion       REAL    NOT NULL,
    intuition          REAL    NOT NULL,
    risk_tolerance     REAL    NOT NULL,
    planning           REAL    NOT NULL,
    collaboration      REAL    NOT NULL,
    decisiveness       REAL    NOT NULL,
    openness           REAL    NOT NULL,
    ambition           REAL    NOT NULL,
    completeness       REAL    NOT NULL,
    confidence         REAL    NOT NULL,
    archetype          TEXT,
    details_json       TEXT,
    FOREIGN KEY (user_id) REFERENCES users (id) ON DELETE CASCADE
);

CREATE INDEX IF NOT EXISTS idx_personality_user
    ON personality_scores (user_id, measured_at DESC);

-- 4. user_preferences ------------------------------------------------------
-- kind = 'criterion_weight'  -> adaptive weight of a decision criterion
-- kind = 'facet_signal'      -> learned leaning toward a behavioural facet
CREATE TABLE IF NOT EXISTS user_preferences (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id     INTEGER NOT NULL,
    kind        TEXT    NOT NULL,
    key         TEXT    NOT NULL,
    value       REAL    NOT NULL,
    updated_at  TEXT    NOT NULL,
    UNIQUE (user_id, kind, key),
    FOREIGN KEY (user_id) REFERENCES users (id) ON DELETE CASCADE
);

-- 5. user_goals ------------------------------------------------------------
CREATE TABLE IF NOT EXISTS user_goals (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id     INTEGER NOT NULL,
    title       TEXT    NOT NULL,
    category    TEXT,
    horizon     TEXT,
    rationale   TEXT,
    source      TEXT    NOT NULL DEFAULT 'profile',
    progress    INTEGER NOT NULL DEFAULT 0,
    status      TEXT    NOT NULL DEFAULT 'active',
    created_at  TEXT    NOT NULL,
    updated_at  TEXT    NOT NULL,
    FOREIGN KEY (user_id) REFERENCES users (id) ON DELETE CASCADE
);

CREATE INDEX IF NOT EXISTS idx_goals_user ON user_goals (user_id);

-- 6. decision_scenarios ----------------------------------------------------
CREATE TABLE IF NOT EXISTS decision_scenarios (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id       INTEGER NOT NULL,
    scenario_text TEXT    NOT NULL,
    scenario_type TEXT    NOT NULL,
    urgency       REAL    NOT NULL DEFAULT 0.5,
    created_at    TEXT    NOT NULL,
    FOREIGN KEY (user_id) REFERENCES users (id) ON DELETE CASCADE
);

-- 7. decision_options ------------------------------------------------------
CREATE TABLE IF NOT EXISTS decision_options (
    id           INTEGER PRIMARY KEY AUTOINCREMENT,
    scenario_id  INTEGER NOT NULL,
    label        TEXT    NOT NULL,
    position     INTEGER NOT NULL,
    facets_json  TEXT,
    FOREIGN KEY (scenario_id) REFERENCES decision_scenarios (id) ON DELETE CASCADE
);

-- 8. decision_history ------------------------------------------------------
CREATE TABLE IF NOT EXISTS decision_history (
    id               INTEGER PRIMARY KEY AUTOINCREMENT,
    scenario_id      INTEGER NOT NULL,
    user_id          INTEGER NOT NULL,
    chosen_option_id INTEGER,
    chosen_label     TEXT,
    confidence       REAL    NOT NULL,
    scores_json      TEXT    NOT NULL,
    explanation_json TEXT,
    created_at       TEXT    NOT NULL,
    FOREIGN KEY (scenario_id) REFERENCES decision_scenarios (id) ON DELETE CASCADE,
    FOREIGN KEY (user_id) REFERENCES users (id) ON DELETE CASCADE
);

CREATE INDEX IF NOT EXISTS idx_decisions_user
    ON decision_history (user_id, created_at DESC);

-- 9. user_feedback ---------------------------------------------------------
CREATE TABLE IF NOT EXISTS user_feedback (
    id                INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id           INTEGER NOT NULL,
    decision_id       INTEGER NOT NULL,
    feedback_type     TEXT    NOT NULL,           -- correct | incorrect | different
    actual_choice     TEXT,
    note              TEXT,
    weight_delta_json TEXT,
    created_at        TEXT    NOT NULL,
    FOREIGN KEY (user_id) REFERENCES users (id) ON DELETE CASCADE,
    FOREIGN KEY (decision_id) REFERENCES decision_history (id) ON DELETE CASCADE
);

CREATE INDEX IF NOT EXISTS idx_feedback_user
    ON user_feedback (user_id, created_at DESC);

-- 10. chat_history ---------------------------------------------------------
CREATE TABLE IF NOT EXISTS chat_history (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id    INTEGER NOT NULL,
    role       TEXT    NOT NULL,                  -- user | assistant
    content    TEXT    NOT NULL,
    intent     TEXT,
    meta_json  TEXT,
    created_at TEXT    NOT NULL,
    FOREIGN KEY (user_id) REFERENCES users (id) ON DELETE CASCADE
);

CREATE INDEX IF NOT EXISTS idx_chat_user
    ON chat_history (user_id, created_at DESC);

-- 11. daily_plans -----------------------------------------------------------
-- One generated plan per user per calendar day (extension module).
CREATE TABLE IF NOT EXISTS daily_plans (
    id           INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id      INTEGER NOT NULL,
    plan_date    TEXT    NOT NULL,               -- ISO date, YYYY-MM-DD
    generated_at TEXT    NOT NULL,
    UNIQUE (user_id, plan_date),
    FOREIGN KEY (user_id) REFERENCES users (id) ON DELETE CASCADE
);

-- 12. daily_plan_items ------------------------------------------------------
CREATE TABLE IF NOT EXISTS daily_plan_items (
    id           INTEGER PRIMARY KEY AUTOINCREMENT,
    plan_id      INTEGER NOT NULL,
    user_id      INTEGER NOT NULL,
    position     INTEGER NOT NULL,
    title        TEXT    NOT NULL,
    reason       TEXT,
    kind         TEXT    NOT NULL DEFAULT 'custom',  -- goal | priority | advisor | custom
    goal_id      INTEGER,
    done         INTEGER NOT NULL DEFAULT 0,
    completed_at TEXT,
    FOREIGN KEY (plan_id) REFERENCES daily_plans (id) ON DELETE CASCADE,
    FOREIGN KEY (user_id) REFERENCES users (id) ON DELETE CASCADE,
    FOREIGN KEY (goal_id) REFERENCES user_goals (id) ON DELETE SET NULL
);

CREATE INDEX IF NOT EXISTS idx_plan_items
    ON daily_plan_items (user_id, plan_id, position);
