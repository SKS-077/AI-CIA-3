"""EXTENSION MODULE :: Daily Plan.

Turns the profile into a small, persistent, checkable plan for today:

* carries over up to two unfinished items from the most recent previous plan,
* adds goal-linked items for the least advanced active goals,
* protects the top-ranked priority,
* adds one advisor recommendation that is not already in the plan,
* tracks completion, a day streak and goal progress.

The plan is generated once per calendar day and stored in `daily_plans` /
`daily_plan_items`, so checking an item off survives a reload or a restart.
"""

from __future__ import annotations

from datetime import date, timedelta

from agent import recommendation as rec
from agent.memory import KnowledgeBase
from database import db

MAX_ITEMS = 5
MAX_CARRYOVER = 2
GOAL_PROGRESS_STEP = 5

KIND_LABELS = {
    "goal": "Goal",
    "priority": "Priority",
    "advisor": "Advisor",
    "custom": "Custom",
}


def today() -> str:
    return date.today().isoformat()


def _previous_plan(user_id: int) -> dict | None:
    for plan in db.recent_plans(user_id, limit=5):
        if plan["plan_date"] == today():
            continue
        full = db.get_plan(user_id, plan["plan_date"])
        if full and any(not item["done"] for item in full["items"]):
            return full
    return None


def carryover_items(user_id: int) -> list[dict]:
    """Unfinished items from the most recent previous plan (max two)."""
    previous = _previous_plan(user_id)
    if not previous:
        return []
    items: list[dict] = []
    for item in previous["items"]:
        if item["done"]:
            continue
        items.append(
            {
                "title": item["title"],
                "reason": f"Carried over unfinished from {previous['plan_date']}.",
                "kind": item["kind"] if item["kind"] in KIND_LABELS else "custom",
                "goal_id": item.get("goal_id"),
            }
        )
        if len(items) >= MAX_CARRYOVER:
            break
    return items


def generate_items(kb: KnowledgeBase, carryover: list[dict] | None = None) -> list[dict]:
    """Deterministic plan generation from stored goals, priorities and rules."""
    items: list[dict] = []
    seen: set[str] = set()

    def add(title: str, reason: str, kind: str, goal_id: int | None = None) -> None:
        key = title.strip().lower()
        if not key or key in seen or len(items) >= MAX_ITEMS:
            return
        seen.add(key)
        items.append({"title": title.strip(), "reason": reason, "kind": kind, "goal_id": goal_id})

    for item in carryover or []:
        add(item["title"], item["reason"], item["kind"], item.get("goal_id"))

    active = [goal for goal in kb.goals if goal["status"] == "active"]
    for goal in sorted(active, key=lambda row: int(row["progress"]))[:2]:
        add(
            f"Advance: {goal['title']}",
            f"Goal at {goal['progress']}% - one of your least advanced active goals.",
            "goal",
            goal["id"],
        )

    priorities = list(kb.answers.get("priorities") or [])
    if priorities:
        add(
            f"Protect time for {priorities[0]}",
            "Your top-ranked priority - the criterion that carries the most weight in your decisions.",
            "priority",
        )

    for suggestion in rec.recommend_goals(kb, limit=4):
        add(suggestion["title"], suggestion["evidence"], "advisor")

    if not items:
        add(
            "Write down one goal for this month",
            "No goals are stored yet, so the plan has nothing to work from.",
            "custom",
        )
    return items[:MAX_ITEMS]


def ensure_today(user_id: int, kb: KnowledgeBase | None = None) -> dict:
    """Return today's plan, generating and persisting it on first access."""
    kb = kb or KnowledgeBase(user_id)
    plan = db.get_plan(user_id, today())
    if plan:
        return plan
    plan_id = db.get_or_create_plan(user_id, today())
    for item in generate_items(kb, carryover=carryover_items(user_id)):
        db.add_plan_item(
            plan_id,
            user_id,
            item["title"],
            item["reason"],
            item["kind"],
            item.get("goal_id"),
        )
    return db.get_plan(user_id, today()) or {"items": [], "plan_date": today(), "id": plan_id}


def summary(plan: dict) -> dict:
    items = plan.get("items") or []
    total = len(items)
    done = sum(1 for item in items if item["done"])
    return {
        "total": total,
        "done": done,
        "remaining": total - done,
        "pct": (done / total) if total else 0.0,
    }


def toggle(user_id: int, item_id: int, done: bool) -> dict | None:
    """Check an item off (or back on) and mirror it into goal progress."""
    item = db.set_plan_item_done(item_id, user_id, done)
    if not item or not item.get("goal_id"):
        return item
    goal = next((row for row in db.get_goals(user_id) if row["id"] == item["goal_id"]), None)
    if not goal:
        return item
    delta = GOAL_PROGRESS_STEP if done else -GOAL_PROGRESS_STEP
    new_progress = max(0, min(100, int(goal["progress"]) + delta))
    db.update_goal(goal["id"], user_id, progress=new_progress)
    item["goal_progress"] = new_progress
    return item


def add_custom(user_id: int, title: str, reason: str = "Added by you.") -> int:
    plan_id = db.get_or_create_plan(user_id, today())
    return db.add_plan_item(plan_id, user_id, title, reason, "custom", None)


def regenerate(user_id: int, kb: KnowledgeBase) -> int:
    """Replace unfinished items with freshly generated ones, keeping completed work."""
    plan = ensure_today(user_id, kb)
    db.delete_plan_items(plan["id"], user_id, only_undone=True)
    current = db.get_plan(user_id, today())["items"]
    existing = {item["title"].strip().lower() for item in current}
    # Completed items are kept, so the budget for new items shrinks accordingly.
    budget = max(0, MAX_ITEMS - len(current))
    added = 0
    for item in generate_items(kb, carryover=[]):
        if added >= budget:
            break
        if item["title"].strip().lower() in existing:
            continue
        db.add_plan_item(
            plan["id"], user_id, item["title"], item["reason"], item["kind"], item.get("goal_id")
        )
        existing.add(item["title"].strip().lower())
        added += 1
    return added


def streak(user_id: int) -> int:
    """Consecutive days, ending today or yesterday, where every item was done."""
    plans = {plan["plan_date"]: plan for plan in db.recent_plans(user_id, limit=45)}
    cursor = date.today()
    current = plans.get(cursor.isoformat())
    if not (current and current["total"] and current["done"] == current["total"]):
        cursor -= timedelta(days=1)
    count = 0
    while True:
        plan = plans.get(cursor.isoformat())
        if plan and plan["total"] and plan["done"] == plan["total"]:
            count += 1
            cursor -= timedelta(days=1)
        else:
            break
    return count


def briefing(plan: dict, kb: KnowledgeBase, streak_count: int | None = None) -> str:
    """Plain text suitable for speech synthesis."""
    items = plan.get("items") or []
    stats = summary(plan)
    streak_count = streak(kb.user_id) if streak_count is None else streak_count
    if not items:
        return (
            f"Good morning {kb.display_name}. There is nothing on today's plan yet. "
            "Open the Daily Plan page and rebuild it from your goals."
        )

    lines = [f"Good morning {kb.display_name}."]
    lines.append(
        f"Today's plan has {stats['total']} items and {stats['done']} already done."
    )
    for index, item in enumerate(items, start=1):
        state = "done" if item["done"] else "open"
        reason = (item.get("reason") or "").rstrip(".")
        lines.append(f"{index}. {item['title']} - {state}. {reason}.")
    if streak_count:
        lines.append(f"You are on a {streak_count} day streak. Keep it going.")
    lines.append(
        "This plan is generated from your saved goals and priorities, not from a prediction about your day."
    )
    return " ".join(lines)
