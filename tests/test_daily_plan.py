"""Daily plan generation, persistence, completion, streak and voice text."""

from __future__ import annotations

from datetime import date, timedelta

from agent import daily_plan
from database import db


def test_plan_is_generated_and_idempotent(kb):
    plan = daily_plan.ensure_today(kb.user_id, kb)
    assert plan["plan_date"] == date.today().isoformat()
    assert 1 <= len(plan["items"]) <= daily_plan.MAX_ITEMS
    assert all(item["title"].strip() for item in plan["items"])

    again = daily_plan.ensure_today(kb.user_id, kb)
    assert [item["id"] for item in again["items"]] == [item["id"] for item in plan["items"]]


def test_plan_uses_goals_and_top_priority(kb):
    plan = daily_plan.ensure_today(kb.user_id, kb)
    kinds = {item["kind"] for item in plan["items"]}
    assert "goal" in kinds, "an active goal should become a plan item"
    assert any(item["goal_id"] for item in plan["items"]), "goal items must link to the goal row"
    titles = " ".join(item["title"] for item in plan["items"]).lower()
    assert "protect time for" in titles, "the top-ranked priority must be protected"


def test_plan_items_are_unique(kb):
    plan = daily_plan.ensure_today(kb.user_id, kb)
    titles = [item["title"].strip().lower() for item in plan["items"]]
    assert len(titles) == len(set(titles))


def test_toggling_updates_goal_progress_both_ways(kb):
    plan = daily_plan.ensure_today(kb.user_id, kb)
    goal_item = next(item for item in plan["items"] if item["goal_id"])
    goals = {goal["id"]: goal for goal in db.get_goals(kb.user_id)}
    before = goals[goal_item["goal_id"]]["progress"]

    daily_plan.toggle(kb.user_id, goal_item["id"], True)
    after = {goal["id"]: goal for goal in db.get_goals(kb.user_id)}[goal_item["goal_id"]]["progress"]
    assert after == min(100, before + daily_plan.GOAL_PROGRESS_STEP)

    daily_plan.toggle(kb.user_id, goal_item["id"], False)
    restored = {goal["id"]: goal for goal in db.get_goals(kb.user_id)}[goal_item["goal_id"]]["progress"]
    assert restored == before


def test_completion_and_streak(kb):
    plan = daily_plan.ensure_today(kb.user_id, kb)
    for item in plan["items"]:
        daily_plan.toggle(kb.user_id, item["id"], True)

    stored = db.get_plan(kb.user_id, daily_plan.today())
    stats = daily_plan.summary(stored)
    assert stats["done"] == stats["total"] and stats["pct"] == 1.0
    assert daily_plan.streak(kb.user_id) == 1

    daily_plan.toggle(kb.user_id, plan["items"][0]["id"], False)
    assert daily_plan.streak(kb.user_id) == 0


def test_custom_items_and_removal(kb):
    before = len(daily_plan.ensure_today(kb.user_id, kb)["items"])
    item_id = daily_plan.add_custom(kb.user_id, "Call the internship coordinator")
    plan = daily_plan.ensure_today(kb.user_id, kb)
    assert len(plan["items"]) == before + 1
    custom = next(item for item in plan["items"] if item["id"] == item_id)
    assert custom["kind"] == "custom"

    db.delete_plan_item(item_id, kb.user_id)
    assert len(daily_plan.ensure_today(kb.user_id, kb)["items"]) == before


def test_yesterday_carries_over_and_regeneration_keeps_done_work(kb):
    yesterday = (date.today() - timedelta(days=1)).isoformat()
    plan_id = db.get_or_create_plan(kb.user_id, yesterday)
    db.add_plan_item(plan_id, kb.user_id, "Finish the sample chapter", "Left over", "custom")

    today_plan = daily_plan.ensure_today(kb.user_id, kb)
    assert any(
        "carried over" in (item.get("reason") or "").lower() for item in today_plan["items"]
    )

    first = today_plan["items"][0]
    daily_plan.toggle(kb.user_id, first["id"], True)
    daily_plan.regenerate(kb.user_id, kb)

    after = daily_plan.ensure_today(kb.user_id, kb)
    assert len(after["items"]) <= daily_plan.MAX_ITEMS
    assert any(item["id"] == first["id"] and item["done"] for item in after["items"])


def test_briefing_is_plain_speakable_text(kb):
    plan = daily_plan.ensure_today(kb.user_id, kb)
    text = daily_plan.briefing(plan, kb)
    assert kb.display_name in text
    assert str(len(plan["items"])) in text
    assert "**" not in text and "`" not in text
    assert "Good morning" in text
    assert len(text) > 80


def test_plan_is_removed_with_the_account(kb):
    daily_plan.ensure_today(kb.user_id, kb)
    assert db.recent_plans(kb.user_id)
    db.delete_user(kb.user_id)
    assert db.query("SELECT COUNT(*) AS c FROM daily_plans")[0]["c"] == 0
    assert db.query("SELECT COUNT(*) AS c FROM daily_plan_items")[0]["c"] == 0
