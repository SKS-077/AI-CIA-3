"""MODULE 8 :: goal advisory and daily focus.

Every recommendation is a rule fired by evidence from the saved profile. A
recommendation carries the evidence that produced it, so the user can judge it
instead of trusting an opaque suggestion.
"""

from __future__ import annotations

from typing import Callable

import config


def _dim(kb, key: str, default: float = 50.0) -> float:
    return float(kb.scores.get(key, default))


def _has_goal(kb, keyword: str) -> bool:
    keyword = keyword.lower()
    return any(keyword in (goal["title"] or "").lower() for goal in kb.goals)


def _candidates(kb) -> list[dict]:
    planning = _dim(kb, "planning")
    extra = _dim(kb, "extraversion")
    risk = _dim(kb, "risk_tolerance")
    decisiveness = _dim(kb, "decisiveness")
    openness = _dim(kb, "openness")
    ambition = _dim(kb, "ambition")
    priorities = list(kb.answers.get("priorities") or [])
    improvement = (kb.answers.get("improvement_areas") or "").strip()
    strengths = (kb.answers.get("strengths") or "").strip()
    study_habit = kb.answers.get("study_habit") or ""

    items: list[dict] = []

    if planning < 55:
        items.append({
            "title": "Design a fixed weekly planning ritual",
            "category": "Productivity",
            "horizon": "This week",
            "rationale": (
                "Your planning score is "
                f"{round(planning)}/100, so structure is the cheapest upgrade available to you. "
                "A repeating ritual turns intentions into scheduled work instead of relying on motivation."
            ),
            "evidence": f"Planning dimension: {round(planning)}/100 (spontaneous side)",
            "first_step": "Block 25 minutes every Sunday to list the week's three must-do items.",
            "match": round(min(97, 50 + (55 - planning) * 0.85)),
        })

    if extra < 45 and "Relationships" in priorities:
        items.append({
            "title": "Schedule one low-pressure social contact each week",
            "category": "Relationships",
            "horizon": "This month",
            "rationale": (
                f"You score {round(extra)}/100 on extraversion but rank relationships highly, "
                "so a small, predictable dose of contact protects the priority without draining you."
            ),
            "evidence": f"Extraversion {round(extra)}/100 with 'Relationships' in your top priorities",
            "first_step": "Put one 30-minute coffee or call in the calendar this week.",
            "match": round(min(95, 55 + (45 - extra) * 0.8)),
        })

    if risk >= 60 and "Financial security" in priorities:
        items.append({
            "title": "Set a risk budget before your next leap",
            "category": "Financial security",
            "horizon": "This month",
            "rationale": (
                f"Your risk appetite is {round(risk)}/100 while financial security is a stated priority. "
                "A pre-committed limit lets you take the bet you want without breaking the priority you value."
            ),
            "evidence": f"Risk appetite {round(risk)}/100 + 'Financial security' priority",
            "first_step": "Decide the maximum amount or time you can lose without changing your plans.",
            "match": round(min(94, 58 + (risk - 60) * 0.7)),
        })

    if decisiveness < 55:
        items.append({
            "title": "Adopt a 10-minute rule for small decisions",
            "category": "Decision making",
            "horizon": "This week",
            "rationale": (
                f"Your decisiveness score is {round(decisiveness)}/100. "
                "Time-boxing reversible choices frees attention for the decisions that actually matter."
            ),
            "evidence": f"Decisiveness: {round(decisiveness)}/100",
            "first_step": "For the next five small decisions, set a 10-minute timer and commit when it rings.",
            "match": round(min(93, 52 + (55 - decisiveness) * 0.9)),
        })

    if ambition >= 62 and not any(goal["category"] == "Career" for goal in kb.goals):
        items.append({
            "title": "Define one career milestone for this semester",
            "category": "Career",
            "horizon": "This semester",
            "rationale": (
                f"Your ambition score is {round(ambition)}/100 but no career goal is stored yet. "
                "A single concrete milestone converts drive into something you can measure."
            ),
            "evidence": f"Ambition {round(ambition)}/100; no career goal saved",
            "first_step": "Write one milestone with a date, then list the three steps that unlock it.",
            "match": round(min(96, 60 + (ambition - 62) * 0.8)),
        })

    if "Health & fitness" in priorities and not _has_goal(kb, "health"):
        items.append({
            "title": "Protect three fixed recovery blocks each week",
            "category": "Health",
            "horizon": "This month",
            "rationale": (
                "Health and fitness sits in your ranked priorities, but no goal tracks it. "
                "Recovery is the input your other goals are built on."
            ),
            "evidence": "'Health & fitness' is a ranked priority; no health goal stored",
            "first_step": "Choose three time slots for sleep, movement or rest and treat them as meetings.",
            "match": 82,
        })

    if openness >= 65:
        items.append({
            "title": "Run a monthly exploration sprint",
            "category": "Learning",
            "horizon": "This month",
            "rationale": (
                f"Openness is {round(openness)}/100, your strongest appetite for new input. "
                "A bounded monthly experiment turns curiosity into evidence rather than scattered browsing."
            ),
            "evidence": f"Openness: {round(openness)}/100",
            "first_step": "Pick one topic, give it four hours this month, and write down what you would do differently.",
            "match": round(min(92, 55 + (openness - 65) * 0.8)),
        })

    if study_habit == "Last-minute sprints":
        items.append({
            "title": "Start assignments 48 hours before the deadline",
            "category": "Study",
            "horizon": "This week",
            "rationale": (
                "Your stored study habit is 'Last-minute sprints'. "
                "A two-day buffer keeps the intensity you like while removing the avoidable failure mode."
            ),
            "evidence": "Study habit: Last-minute sprints",
            "first_step": "Put a 'start now' reminder two days before the next deadline.",
            "match": 86,
        })

    if improvement:
        snippet = improvement if len(improvement) <= 90 else improvement[:87].rstrip() + "..."
        items.append({
            "title": "Turn your growth area into one weekly action",
            "category": "Personal development",
            "horizon": "This month",
            "rationale": (
                f"You described this growth area: \"{snippet}\". "
                "One repeated action beats a long plan you never start."
            ),
            "evidence": f"Your words: \"{snippet}\"",
            "first_step": "Choose the smallest action you could repeat weekly, then schedule the first instance.",
            "match": 88,
        })

    if strengths:
        snippet = strengths if len(strengths) <= 70 else strengths[:67].rstrip() + "..."
        items.append({
            "title": "Put your strongest trait into a visible project",
            "category": "Personal development",
            "horizon": "This semester",
            "rationale": (
                f"You listed \"{snippet}\" as a strength. "
                "Strengths compound when they produce something others can see."
            ),
            "evidence": f"Stated strength: \"{snippet}\"",
            "first_step": "Pick one small deliverable this month that only you could make.",
            "match": 74,
        })

    if not kb.goals:
        items.append({
            "title": "Write down three goals and rank them",
            "category": "Personal development",
            "horizon": "This week",
            "rationale": (
                "No goals are stored yet, so the goal-alignment criterion of every decision is "
                "currently estimated. Three ranked goals make the whole twin sharper."
            ),
            "evidence": "No goals stored in the goal table",
            "first_step": "Add three goals in the Goal Advisor and rank them by importance.",
            "match": 95,
        })

    return items


def recommend_goals(kb, limit: int = 5) -> list[dict]:
    existing = {(goal["title"] or "").strip().lower() for goal in kb.goals}
    seen: set[str] = set()
    output: list[dict] = []
    for item in sorted(_candidates(kb), key=lambda entry: entry["match"], reverse=True):
        key = item["title"].lower()
        if key in existing or key in seen:
            continue
        seen.add(key)
        item = dict(item)
        item["source"] = "advisor"
        item["id"] = key.replace(" ", "-")[:48]
        output.append(item)
        if len(output) >= limit:
            break
    return output


def daily_focus(kb, limit: int = 3) -> list[dict]:
    focus: list[dict] = []
    active = [goal for goal in kb.goals if goal["status"] == "active"]
    for goal in sorted(active, key=lambda item: int(item["progress"]))[:2]:
        focus.append({
            "title": f"Advance: {goal['title']}",
            "why": f"It is at {goal['progress']}% - your least advanced active goal.",
        })
    priorities = list(kb.answers.get("priorities") or [])
    if priorities:
        focus.append({
            "title": f"Protect time for {priorities[0]}",
            "why": "It is your top-ranked priority, so decisions that serve it score highest.",
        })
    if len(focus) < limit:
        for recommendation in recommend_goals(kb, limit=limit):
            focus.append({"title": recommendation["title"], "why": recommendation["evidence"]})
            if len(focus) >= limit:
                break
    if not focus:
        focus.append({
            "title": "Build your AI identity profile first",
            "why": "The twin needs profile data before it can prioritise for you.",
        })
    return focus[:limit]


def goal_snapshot(kb) -> dict:
    from database import db

    summary = db.goal_summary(kb.user_id)
    return {
        "active": summary["active"],
        "done": summary["done"],
        "average_progress": round(summary["avg_progress"]) if summary["avg_progress"] is not None else None,
        "goals": summary["goals"],
    }


def weight_explanation(weights: dict[str, float]) -> list[dict]:
    return [
        {
            "criterion": config.CRITERION_LABELS[key],
            "weight_pct": round(value * 100, 1),
            "help": config.CRITERION_HELP[key],
        }
        for key, value in sorted(weights.items(), key=lambda item: item[1], reverse=True)
    ]
