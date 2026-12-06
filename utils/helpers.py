"""Small helpers shared by the views."""

from __future__ import annotations

from datetime import datetime, timezone

import streamlit as st

import config
from database import db
from utils import authentication


def initials(name: str) -> str:
    parts = [part for part in (name or "").replace("_", " ").split() if part]
    if not parts:
        return "AY"
    if len(parts) == 1:
        return parts[0][:2].upper()
    return (parts[0][0] + parts[-1][0]).upper()


def fmt_datetime(value: str | None, fallback: str = "-") -> str:
    if not value:
        return fallback
    try:
        stamp = datetime.fromisoformat(value)
        if stamp.tzinfo is None:
            stamp = stamp.replace(tzinfo=timezone.utc)
        return stamp.astimezone().strftime("%d %b %Y, %H:%M")
    except ValueError:
        return value[:16].replace("T", " ")


def fmt_date(value: str | None) -> str:
    if not value:
        return "-"
    try:
        stamp = datetime.fromisoformat(value)
        return stamp.astimezone().strftime("%d %b %Y")
    except ValueError:
        return value[:10]


def pct(value: float | None, digits: int = 0) -> str:
    if value is None:
        return "-"
    return f"{value * 100:.{digits}f}%"


def band(score: float) -> str:
    return "high" if score >= 65 else ("low" if score <= 35 else "balanced")


def require_profile(kb, feature: str = "this feature") -> bool:
    """Guard used by pages that need saved profile data."""
    if not kb.has_profile:
        st.warning(
            f"Build your AI identity profile first - {feature} needs saved profile data. "
            "Open **AI Identity Builder** in the sidebar."
        )
        return False
    if not kb.has_scores:
        st.warning(
            "Your profile exists but has not been analysed yet. Open **AI Identity Builder** "
            "and save it to generate your personality scores."
        )
        return False
    return True


def flash(message: str) -> None:
    st.session_state["_flash"] = message


def show_flash() -> None:
    message = st.session_state.pop("_flash", None)
    if message:
        st.success(message)


# ---------------------------------------------------------------------------
# Demo data (explicitly labelled everywhere it is used)
# ---------------------------------------------------------------------------
DEMO_ANSWERS = {
    "display_name": "Aarav (demo)",
    "age_range": "18-24",
    "personality_tags": ["Curious", "Logical", "Independent", "Creative", "Disciplined"],
    "social_energy": 38,
    "group_preference": "Small group",
    "analytical_intuitive": 32,
    "planning": 74,
    "risk_tolerance": 58,
    "decision_speed": 44,
    "ambition": 78,
    "motivation": "Curiosity",
    "hobbies": ["Reading", "Coding", "Photography", "Travel", "Music"],
    "favourite_activities": "Building small coding projects, reading non-fiction and long walks while listening to music.",
    "communication_style": "Analytical & detailed",
    "work_environment": "Quiet and alone",
    "study_habit": "Plan roughly, adapt daily",
    "decision_style": "Analyse every option",
    "priorities": ["Career growth", "Continuous learning", "Financial security", "Health & fitness"],
    "goals": [
        "Land a summer internship in data engineering",
        "Build and ship one personal project per semester",
        "Build a six-month emergency fund",
    ],
    "strengths": "Breaking complicated problems into steps and learning new tools quickly.",
    "improvement_areas": "I over-research decisions and delay starting until I feel ready.",
}


def ensure_demo_user() -> dict:
    """Create (or reuse) the demo account. All of its data is sample data."""
    from agent import personality_analyzer

    existing = db.get_user_by_identifier(config.DEMO_USERNAME)
    if existing:
        return existing

    ok, result = authentication.register_user(
        config.DEMO_USERNAME, config.DEMO_EMAIL, config.DEMO_PASSWORD
    )
    if not ok:
        fallback = db.get_user_by_identifier(config.DEMO_USERNAME)
        if fallback:
            return fallback
        raise RuntimeError(result)

    user_id = int(result)
    db.save_profile(user_id, DEMO_ANSWERS)
    analysis = personality_analyzer.analyze(DEMO_ANSWERS)
    db.save_personality(user_id, analysis)
    db.set_preferences(user_id, "criterion_weight", config.DEFAULT_CRITERION_WEIGHTS)
    db.sync_profile_goals(user_id, DEMO_ANSWERS["goals"])
    db.add_goal(
        user_id,
        "Run a 4-week deep-work experiment",
        category="Productivity",
        horizon="This month",
        rationale="Sample demo goal created with the demo account.",
        source="advisor",
    )
    for title, progress in (("Land a summer internship in data engineering", 35),):
        for goal in db.get_goals(user_id):
            if goal["title"] == title:
                db.update_goal(goal["id"], user_id, progress=progress)
    return db.get_user(user_id) or {}


def is_demo_user(user: dict | None) -> bool:
    return bool(user and user.get("username") == config.DEMO_USERNAME)
