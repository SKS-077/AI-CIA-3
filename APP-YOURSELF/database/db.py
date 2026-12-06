"""SQLite persistence layer.

The module exposes small, explicit functions instead of an ORM so that every
SQL statement used by the application can be read and explained directly.
A fresh connection is opened per operation which keeps the app safe under
Streamlit's threaded script runner.
"""

from __future__ import annotations

import json
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterable, Sequence

import config

_initialised: set[str] = set()
_db_path: Path = Path(config.DB_PATH)


# ---------------------------------------------------------------------------
# Connection management
# ---------------------------------------------------------------------------
def set_db_path(path: str | Path) -> None:
    """Point the layer at another SQLite file (used by the test-suite)."""
    global _db_path
    _db_path = Path(path)


def get_db_path() -> Path:
    return _db_path


def now_iso() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


@contextmanager
def connection():
    _db_path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(_db_path, timeout=30)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def init_db(force: bool = False) -> None:
    """Create every table/index if it does not exist yet."""
    key = str(_db_path.resolve())
    if key in _initialised and not force:
        return
    schema = Path(config.SCHEMA_PATH).read_text(encoding="utf-8")
    with connection() as conn:
        conn.executescript(schema)
    _initialised.add(key)


def execute(sql: str, params: Sequence[Any] = ()) -> int:
    with connection() as conn:
        cur = conn.execute(sql, params)
        return int(cur.lastrowid or 0)


def execute_many(sql: str, rows: Iterable[Sequence[Any]]) -> None:
    with connection() as conn:
        conn.executemany(sql, rows)


def query(sql: str, params: Sequence[Any] = ()) -> list[dict]:
    with connection() as conn:
        return [dict(row) for row in conn.execute(sql, params).fetchall()]


def query_one(sql: str, params: Sequence[Any] = ()) -> dict | None:
    with connection() as conn:
        row = conn.execute(sql, params).fetchone()
        return dict(row) if row else None


def dumps(value: Any) -> str:
    return json.dumps(value, ensure_ascii=False)


def loads(value: Any, fallback: Any = None) -> Any:
    if value in (None, ""):
        return fallback
    try:
        return json.loads(value)
    except (TypeError, ValueError):
        return fallback


# ---------------------------------------------------------------------------
# 1. Users
# ---------------------------------------------------------------------------
def create_user(username: str, email: str, password_hash: str) -> int:
    return execute(
        "INSERT INTO users (username, email, password_hash, created_at) VALUES (?, ?, ?, ?)",
        (username.strip(), email.strip().lower(), password_hash, now_iso()),
    )


def get_user(user_id: int) -> dict | None:
    return query_one("SELECT * FROM users WHERE id = ?", (user_id,))


def get_user_by_identifier(identifier: str) -> dict | None:
    return query_one(
        "SELECT * FROM users WHERE username = ? OR email = ?", (identifier.strip(), identifier.strip().lower())
    )


def update_last_login(user_id: int) -> None:
    execute("UPDATE users SET last_login = ? WHERE id = ?", (now_iso(), user_id))


def delete_user(user_id: int) -> None:
    """Cascade-delete the account and every related row."""
    execute("DELETE FROM users WHERE id = ?", (user_id,))


def count_users() -> int:
    row = query_one("SELECT COUNT(*) AS c FROM users")
    return int(row["c"]) if row else 0


# ---------------------------------------------------------------------------
# 2. Profiles
# ---------------------------------------------------------------------------
def save_profile(user_id: int, answers: dict) -> None:
    stamp = now_iso()
    payload = dumps(answers)
    display_name = (answers.get("display_name") or "").strip() or "Unnamed Twin"
    tags = answers.get("personality_tags") or []
    existing = query_one("SELECT id FROM user_profiles WHERE user_id = ?", (user_id,))
    if existing:
        execute(
            """UPDATE user_profiles
               SET display_name = ?, age_range = ?, communication_style = ?,
                   personality_tags = ?, work_environment = ?, motivation = ?,
                   answers_json = ?, updated_at = ?
               WHERE user_id = ?""",
            (
                display_name,
                answers.get("age_range"),
                answers.get("communication_style"),
                ", ".join(tags) if isinstance(tags, list) else str(tags),
                answers.get("work_environment"),
                answers.get("motivation"),
                payload,
                stamp,
                user_id,
            ),
        )
    else:
        execute(
            """INSERT INTO user_profiles
               (user_id, display_name, age_range, communication_style, personality_tags,
                work_environment, motivation, answers_json, created_at, updated_at)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (
                user_id,
                display_name,
                answers.get("age_range"),
                answers.get("communication_style"),
                ", ".join(tags) if isinstance(tags, list) else str(tags),
                answers.get("work_environment"),
                answers.get("motivation"),
                payload,
                stamp,
                stamp,
            ),
        )


def get_profile(user_id: int) -> dict | None:
    row = query_one("SELECT * FROM user_profiles WHERE user_id = ?", (user_id,))
    if row:
        row["answers"] = loads(row.get("answers_json"), {}) or {}
    return row


def get_profile_answers(user_id: int) -> dict | None:
    row = query_one("SELECT answers_json FROM user_profiles WHERE user_id = ?", (user_id,))
    if not row:
        return None
    return loads(row["answers_json"], {}) or {}


def delete_profile(user_id: int) -> None:
    execute("DELETE FROM user_profiles WHERE user_id = ?", (user_id,))


# ---------------------------------------------------------------------------
# 3. Personality scores
# ---------------------------------------------------------------------------
PERSONALITY_COLUMNS = (
    "extraversion",
    "intuition",
    "risk_tolerance",
    "planning",
    "collaboration",
    "decisiveness",
    "openness",
    "ambition",
)


def save_personality(user_id: int, analysis: dict) -> int:
    scores = analysis.get("scores", {})
    values = tuple(float(scores.get(key, 50.0)) for key in PERSONALITY_COLUMNS)
    return execute(
        f"""INSERT INTO personality_scores
            (user_id, measured_at, {', '.join(PERSONALITY_COLUMNS)},
             completeness, confidence, archetype, details_json)
            VALUES (?, ?, {', '.join(['?'] * len(PERSONALITY_COLUMNS))}, ?, ?, ?, ?)""",
        (
            user_id,
            now_iso(),
            *values,
            float(analysis.get("completeness", 0.0)),
            float(analysis.get("confidence", 0.0)),
            (analysis.get("archetype") or {}).get("name"),
            dumps(analysis),
        ),
    )


def get_personality(user_id: int) -> dict | None:
    row = query_one(
        "SELECT * FROM personality_scores WHERE user_id = ? ORDER BY id DESC LIMIT 1", (user_id,)
    )
    if row:
        row["details"] = loads(row.pop("details_json"), {}) or {}
        row["scores"] = {key: float(row.get(key) or 0.0) for key in PERSONALITY_COLUMNS}
    return row


def count_personality_measurements(user_id: int) -> int:
    row = query_one("SELECT COUNT(*) AS c FROM personality_scores WHERE user_id = ?", (user_id,))
    return int(row["c"]) if row else 0


# ---------------------------------------------------------------------------
# 4. Preferences (adaptive weights and learned facet signals)
# ---------------------------------------------------------------------------
def set_preference(user_id: int, kind: str, key: str, value: float) -> None:
    execute(
        """INSERT INTO user_preferences (user_id, kind, key, value, updated_at)
           VALUES (?, ?, ?, ?, ?)
           ON CONFLICT(user_id, kind, key)
           DO UPDATE SET value = excluded.value, updated_at = excluded.updated_at""",
        (user_id, kind, key, float(value), now_iso()),
    )


def set_preferences(user_id: int, kind: str, values: dict[str, float]) -> None:
    stamp = now_iso()
    with connection() as conn:
        for key, value in values.items():
            conn.execute(
                """INSERT INTO user_preferences (user_id, kind, key, value, updated_at)
                   VALUES (?, ?, ?, ?, ?)
                   ON CONFLICT(user_id, kind, key)
                   DO UPDATE SET value = excluded.value, updated_at = excluded.updated_at""",
                (user_id, kind, key, float(value), stamp),
            )


def get_preferences(user_id: int, kind: str | None = None) -> dict[str, float]:
    if kind:
        rows = query(
            "SELECT key, value FROM user_preferences WHERE user_id = ? AND kind = ?", (user_id, kind)
        )
    else:
        rows = query("SELECT key, value FROM user_preferences WHERE user_id = ?", (user_id,))
    return {row["key"]: float(row["value"]) for row in rows}


def reset_preferences(user_id: int) -> None:
    execute("DELETE FROM user_preferences WHERE user_id = ?", (user_id,))


# ---------------------------------------------------------------------------
# 5. Goals
# ---------------------------------------------------------------------------
def add_goal(
    user_id: int,
    title: str,
    category: str = "Personal",
    horizon: str = "This month",
    rationale: str = "",
    source: str = "profile",
) -> int:
    stamp = now_iso()
    return execute(
        """INSERT INTO user_goals
           (user_id, title, category, horizon, rationale, source, progress, status, created_at, updated_at)
           VALUES (?, ?, ?, ?, ?, ?, 0, 'active', ?, ?)""",
        (user_id, title.strip(), category, horizon, rationale, source, stamp, stamp),
    )


def get_goals(user_id: int, status: str | None = None) -> list[dict]:
    if status:
        return query(
            "SELECT * FROM user_goals WHERE user_id = ? AND status = ? ORDER BY id", (user_id, status)
        )
    return query("SELECT * FROM user_goals WHERE user_id = ? ORDER BY status, id", (user_id,))


def update_goal(
    goal_id: int, user_id: int, progress: int | None = None, status: str | None = None
) -> None:
    sets, params = [], []
    if progress is not None:
        sets.append("progress = ?")
        params.append(max(0, min(100, int(progress))))
    if status is not None:
        sets.append("status = ?")
        params.append(status)
        if status == "done":
            sets.append("progress = 100")
    if not sets:
        return
    sets.append("updated_at = ?")
    params.extend([now_iso(), goal_id, user_id])
    execute(f"UPDATE user_goals SET {', '.join(sets)} WHERE id = ? AND user_id = ?", params)


def delete_goal(goal_id: int, user_id: int) -> None:
    execute("DELETE FROM user_goals WHERE id = ? AND user_id = ?", (goal_id, user_id))


def sync_profile_goals(user_id: int, titles: Iterable[str]) -> int:
    """Add goals typed into the questionnaire, keep progress on existing ones."""
    existing = {g["title"].strip().lower() for g in get_goals(user_id)}
    added = 0
    for title in titles:
        clean = (title or "").strip()
        if not clean or clean.lower() in existing:
            continue
        add_goal(user_id, clean, category="Personal", horizon="This semester", source="profile")
        existing.add(clean.lower())
        added += 1
    return added


def clear_goals(user_id: int, source: str | None = None) -> None:
    if source:
        execute("DELETE FROM user_goals WHERE user_id = ? AND source = ?", (user_id, source))
    else:
        execute("DELETE FROM user_goals WHERE user_id = ?", (user_id,))


# ---------------------------------------------------------------------------
# 6-8. Decisions
# ---------------------------------------------------------------------------
def save_decision(
    user_id: int,
    scenario_text: str,
    scenario_type: str,
    urgency: float,
    options: list[dict],
    result: dict,
) -> int:
    """Persist scenario + options + result atomically, return decision id."""
    stamp = now_iso()
    with connection() as conn:
        cur = conn.execute(
            """INSERT INTO decision_scenarios (user_id, scenario_text, scenario_type, urgency, created_at)
               VALUES (?, ?, ?, ?, ?)""",
            (user_id, scenario_text.strip(), scenario_type, float(urgency), stamp),
        )
        scenario_id = int(cur.lastrowid)

        option_ids: dict[str, int] = {}
        for position, option in enumerate(options):
            label = str(option.get("label", "")).strip()
            oc = conn.execute(
                """INSERT INTO decision_options (scenario_id, label, position, facets_json)
                   VALUES (?, ?, ?, ?)""",
                (scenario_id, label, position, dumps(option.get("facets") or {})),
            )
            option_ids[label] = int(oc.lastrowid)

        chosen_label = result.get("winner") or ""
        cur = conn.execute(
            """INSERT INTO decision_history
               (scenario_id, user_id, chosen_option_id, chosen_label, confidence,
                scores_json, explanation_json, created_at)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
            (
                scenario_id,
                user_id,
                option_ids.get(chosen_label),
                chosen_label,
                float(result.get("confidence", 0.0)),
                dumps(result),
                dumps({"summary": result.get("summary", ""), "steps": result.get("reasoning_steps", [])}),
                stamp,
            ),
        )
        return int(cur.lastrowid)


def get_decisions(user_id: int, limit: int = 25) -> list[dict]:
    rows = query(
        """SELECT dh.id, dh.confidence, dh.chosen_label, dh.scores_json, dh.created_at,
                  ds.scenario_text, ds.scenario_type, ds.urgency,
                  (SELECT f.feedback_type FROM user_feedback f
                    WHERE f.decision_id = dh.id ORDER BY f.id DESC LIMIT 1) AS feedback,
                  (SELECT f.actual_choice FROM user_feedback f
                    WHERE f.decision_id = dh.id ORDER BY f.id DESC LIMIT 1) AS actual_choice
           FROM decision_history dh
           JOIN decision_scenarios ds ON ds.id = dh.scenario_id
           WHERE dh.user_id = ?
           ORDER BY dh.id DESC
           LIMIT ?""",
        (user_id, int(limit)),
    )
    for row in rows:
        row["result"] = loads(row.pop("scores_json"), {}) or {}
    return rows


def get_decision(decision_id: int, user_id: int) -> dict | None:
    row = query_one(
        "SELECT * FROM decision_history WHERE id = ? AND user_id = ?", (decision_id, user_id)
    )
    if row:
        row["result"] = loads(row.pop("scores_json"), {}) or {}
    return row


def count_decisions(user_id: int) -> int:
    row = query_one("SELECT COUNT(*) AS c FROM decision_history WHERE user_id = ?", (user_id,))
    return int(row["c"]) if row else 0


def delete_decisions(user_id: int) -> int:
    rows = query("SELECT scenario_id FROM decision_history WHERE user_id = ?", (user_id,))
    for row in rows:
        execute("DELETE FROM decision_scenarios WHERE id = ? AND user_id = ?", (row["scenario_id"], user_id))
    return len(rows)


# ---------------------------------------------------------------------------
# 9. Feedback
# ---------------------------------------------------------------------------
def add_feedback(
    user_id: int,
    decision_id: int,
    feedback_type: str,
    actual_choice: str | None = None,
    note: str | None = None,
    weight_delta: dict | None = None,
) -> int:
    return execute(
        """INSERT INTO user_feedback
           (user_id, decision_id, feedback_type, actual_choice, note, weight_delta_json, created_at)
           VALUES (?, ?, ?, ?, ?, ?, ?)""",
        (user_id, decision_id, feedback_type, actual_choice, note, dumps(weight_delta or {}), now_iso()),
    )


def get_feedback(user_id: int, limit: int = 50) -> list[dict]:
    rows = query(
        """SELECT f.*, dh.chosen_label
           FROM user_feedback f
           JOIN decision_history dh ON dh.id = f.decision_id
           WHERE f.user_id = ?
           ORDER BY f.id ASC
           LIMIT ?""",
        (user_id, int(limit)),
    )
    for row in rows:
        row["weight_delta"] = loads(row.pop("weight_delta_json"), {}) or {}
    return rows


def feedback_for_decision(decision_id: int) -> dict | None:
    return query_one(
        "SELECT * FROM user_feedback WHERE decision_id = ? ORDER BY id DESC LIMIT 1", (decision_id,)
    )


def feedback_stats(user_id: int) -> dict:
    rows = query("SELECT feedback_type, COUNT(*) AS c FROM user_feedback WHERE user_id = ? GROUP BY feedback_type", (user_id,))
    counts = {row["feedback_type"]: int(row["c"]) for row in rows}
    total = sum(counts.values())
    correct = counts.get("correct", 0)
    return {
        "total": total,
        "correct": correct,
        "incorrect": counts.get("incorrect", 0),
        "different": counts.get("different", 0),
        "agreement": (correct / total) if total else None,
    }


# ---------------------------------------------------------------------------
# 10. Chat history
# ---------------------------------------------------------------------------
def add_chat_message(
    user_id: int, role: str, content: str, intent: str | None = None, meta: dict | None = None
) -> int:
    return execute(
        """INSERT INTO chat_history (user_id, role, content, intent, meta_json, created_at)
           VALUES (?, ?, ?, ?, ?, ?)""",
        (user_id, role, content, intent, dumps(meta or {}), now_iso()),
    )


def get_chat_messages(user_id: int, limit: int = 200) -> list[dict]:
    rows = query(
        "SELECT * FROM chat_history WHERE user_id = ? ORDER BY id DESC LIMIT ?", (user_id, int(limit))
    )
    rows.reverse()
    for row in rows:
        row["meta"] = loads(row.pop("meta_json"), {}) or {}
    return rows


def clear_chat(user_id: int) -> int:
    row = query_one("SELECT COUNT(*) AS c FROM chat_history WHERE user_id = ?", (user_id,))
    execute("DELETE FROM chat_history WHERE user_id = ?", (user_id,))
    return int(row["c"]) if row else 0


def count_chat(user_id: int, role: str | None = None) -> int:
    if role:
        row = query_one("SELECT COUNT(*) AS c FROM chat_history WHERE user_id = ? AND role = ?", (user_id, role))
    else:
        row = query_one("SELECT COUNT(*) AS c FROM chat_history WHERE user_id = ?", (user_id,))
    return int(row["c"]) if row else 0


# ---------------------------------------------------------------------------
# Analytics helpers
# ---------------------------------------------------------------------------
def goal_summary(user_id: int) -> dict:
    rows = get_goals(user_id)
    active = [g for g in rows if g["status"] == "active"]
    done = [g for g in rows if g["status"] == "done"]
    avg = sum(int(g["progress"]) for g in active) / len(active) if active else None
    return {
        "total": len(rows),
        "active": len(active),
        "done": len(done),
        "avg_progress": avg,
        "goals": rows,
    }


def recent_activity(user_id: int, limit: int = 8) -> list[dict]:
    items: list[dict] = []
    for row in query(
        "SELECT created_at, content, intent FROM chat_history WHERE user_id = ? AND role = 'assistant' ORDER BY id DESC LIMIT ?",
        (user_id, limit),
    ):
        items.append(
            {"kind": "chat", "at": row["created_at"], "text": (row["content"] or "")[:110], "tag": row.get("intent")}
        )
    for row in query(
        """SELECT dh.created_at, ds.scenario_text, dh.chosen_label, dh.confidence
           FROM decision_history dh JOIN decision_scenarios ds ON ds.id = dh.scenario_id
           WHERE dh.user_id = ? ORDER BY dh.id DESC LIMIT ?""",
        (user_id, limit),
    ):
        items.append(
            {
                "kind": "decision",
                "at": row["created_at"],
                "text": f"Chose '{row['chosen_label']}' for: {row['scenario_text'][:70]}",
                "tag": f"{round(float(row['confidence']) * 100)}% confidence",
            }
        )
    for row in query(
        "SELECT created_at, feedback_type, actual_choice FROM user_feedback WHERE user_id = ? ORDER BY id DESC LIMIT ?",
        (user_id, limit),
    ):
        items.append(
            {
                "kind": "feedback",
                "at": row["created_at"],
                "text": f"Feedback: {row['feedback_type']}" + (f" ({row['actual_choice']})" if row["actual_choice"] else ""),
                "tag": "learning",
            }
        )
    items.sort(key=lambda item: item["at"] or "", reverse=True)
    return items[:limit]


def export_user_data(user_id: int) -> dict:
    user = get_user(user_id) or {}
    return {
        "exported_at": now_iso(),
        "app": config.APP_NAME,
        "version": config.VERSION,
        "account": {
            "username": user.get("username"),
            "email": user.get("email"),
            "created_at": user.get("created_at"),
            "last_login": user.get("last_login"),
        },
        "profile": get_profile(user_id),
        "personality": get_personality(user_id),
        "preferences": {
            "criterion_weights": get_preferences(user_id, "criterion_weight"),
            "facet_signals": get_preferences(user_id, "facet_signal"),
        },
        "goals": get_goals(user_id),
        "decisions": get_decisions(user_id, limit=200),
        "feedback": get_feedback(user_id, limit=200),
        "chat_history": get_chat_messages(user_id, limit=500),
    }


def reset_twin(user_id: int) -> None:
    """Clear the learned personality model + adaptive weights (keeps account)."""
    execute("DELETE FROM personality_scores WHERE user_id = ?", (user_id,))
    execute("DELETE FROM user_preferences WHERE user_id = ?", (user_id,))


# ---------------------------------------------------------------------------
# 11-12. Daily plans
# ---------------------------------------------------------------------------
def get_or_create_plan(user_id: int, plan_date: str) -> int:
    row = query_one(
        "SELECT id FROM daily_plans WHERE user_id = ? AND plan_date = ?", (user_id, plan_date)
    )
    if row:
        return int(row["id"])
    return execute(
        "INSERT INTO daily_plans (user_id, plan_date, generated_at) VALUES (?, ?, ?)",
        (user_id, plan_date, now_iso()),
    )


def get_plan(user_id: int, plan_date: str) -> dict | None:
    plan = query_one(
        "SELECT * FROM daily_plans WHERE user_id = ? AND plan_date = ?", (user_id, plan_date)
    )
    if not plan:
        return None
    plan["items"] = query(
        "SELECT * FROM daily_plan_items WHERE plan_id = ? ORDER BY position, id", (plan["id"],)
    )
    for item in plan["items"]:
        item["done"] = bool(item["done"])
    return plan


def add_plan_item(
    plan_id: int,
    user_id: int,
    title: str,
    reason: str = "",
    kind: str = "custom",
    goal_id: int | None = None,
    position: int | None = None,
) -> int:
    if position is None:
        row = query_one(
            "SELECT COALESCE(MAX(position), 0) AS p FROM daily_plan_items WHERE plan_id = ?",
            (plan_id,),
        )
        position = int(row["p"]) + 1 if row else 1
    return execute(
        """INSERT INTO daily_plan_items
           (plan_id, user_id, position, title, reason, kind, goal_id, done)
           VALUES (?, ?, ?, ?, ?, ?, ?, 0)""",
        (plan_id, user_id, position, title.strip(), reason, kind, goal_id),
    )


def get_plan_item(item_id: int, user_id: int) -> dict | None:
    row = query_one(
        "SELECT * FROM daily_plan_items WHERE id = ? AND user_id = ?", (item_id, user_id)
    )
    if row:
        row["done"] = bool(row["done"])
    return row


def set_plan_item_done(item_id: int, user_id: int, done: bool) -> dict | None:
    item = get_plan_item(item_id, user_id)
    if not item:
        return None
    stamp = now_iso() if done else None
    execute(
        "UPDATE daily_plan_items SET done = ?, completed_at = ? WHERE id = ? AND user_id = ?",
        (1 if done else 0, stamp, item_id, user_id),
    )
    item["done"] = bool(done)
    item["completed_at"] = stamp
    return item


def delete_plan_item(item_id: int, user_id: int) -> None:
    execute("DELETE FROM daily_plan_items WHERE id = ? AND user_id = ?", (item_id, user_id))


def delete_plan_items(plan_id: int, user_id: int, only_undone: bool = False) -> None:
    if only_undone:
        execute(
            "DELETE FROM daily_plan_items WHERE plan_id = ? AND user_id = ? AND done = 0",
            (plan_id, user_id),
        )
    else:
        execute("DELETE FROM daily_plan_items WHERE plan_id = ? AND user_id = ?", (plan_id, user_id))


def recent_plans(user_id: int, limit: int = 7) -> list[dict]:
    plans = query(
        "SELECT * FROM daily_plans WHERE user_id = ? ORDER BY plan_date DESC LIMIT ?",
        (user_id, int(limit)),
    )
    for plan in plans:
        items = query("SELECT done FROM daily_plan_items WHERE plan_id = ?", (plan["id"],))
        plan["total"] = len(items)
        plan["done"] = sum(1 for item in items if item["done"])
    return plans


def clear_plans(user_id: int) -> int:
    row = query_one("SELECT COUNT(*) AS c FROM daily_plans WHERE user_id = ?", (user_id,))
    execute("DELETE FROM daily_plans WHERE user_id = ?", (user_id,))
    return int(row["c"]) if row else 0
