"""Shared pytest fixtures: every test gets a fresh SQLite database."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import config  # noqa: E402
from agent import personality_analyzer as pa  # noqa: E402
from agent.memory import KnowledgeBase  # noqa: E402
from database import db  # noqa: E402
from utils import authentication  # noqa: E402

SAMPLE_PROFILE = {
    "display_name": "Test Student",
    "age_range": "18-24",
    "personality_tags": ["Logical", "Disciplined", "Independent", "Detail-oriented"],
    "social_energy": 24,
    "group_preference": "One-on-one",
    "analytical_intuitive": 20,
    "planning": 84,
    "risk_tolerance": 28,
    "decision_speed": 40,
    "ambition": 76,
    "motivation": "Achievement",
    "hobbies": ["Reading", "Coding", "Music", "Sport & fitness"],
    "favourite_activities": "Studying in the library and building small coding projects.",
    "communication_style": "Direct & concise",
    "work_environment": "Quiet and alone",
    "study_habit": "Fixed timetable",
    "decision_style": "Analyse every option",
    "priorities": ["Academic excellence", "Career growth", "Financial security", "Health & fitness"],
    "goals": ["Finish the semester with a top grade", "Land a summer internship"],
    "strengths": "Careful planning and steady follow-through.",
    "improvement_areas": "I overthink decisions and start too late.",
}


@pytest.fixture()
def fresh_db(tmp_path):
    db.set_db_path(tmp_path / "appyourself_test.db")
    db.init_db(force=True)
    yield db


@pytest.fixture()
def user_id(fresh_db):
    ok, message = authentication.register_user("test_student", "student@example.com", "StrongPass1")
    assert ok, message
    return int(message)


@pytest.fixture()
def kb(user_id):
    db.save_profile(user_id, dict(SAMPLE_PROFILE))
    analysis = pa.analyze(SAMPLE_PROFILE)
    db.save_personality(user_id, analysis)
    db.set_preferences(user_id, "criterion_weight", config.DEFAULT_CRITERION_WEIGHTS)
    db.sync_profile_goals(user_id, SAMPLE_PROFILE["goals"])
    return KnowledgeBase(user_id)
