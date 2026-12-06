"""Registration, login, persistence and data-deletion tests."""

from __future__ import annotations

import json

import pytest

from database import db
from tests.conftest import SAMPLE_PROFILE
from utils import authentication


def test_password_hash_is_salted_and_verifiable():
    first = authentication.hash_password("StrongPass1")
    second = authentication.hash_password("StrongPass1")
    assert first != second, "each hash must use a fresh salt"
    assert "StrongPass1" not in first
    assert authentication.verify_password("StrongPass1", first)
    assert not authentication.verify_password("wrong", first)
    assert not authentication.verify_password("StrongPass1", "garbage")


def test_duplicate_registration_is_rejected(user_id):
    ok, message = authentication.register_user("test_student", "other@example.com", "StrongPass1")
    assert not ok and "username" in message.lower()
    ok, message = authentication.register_user("another", "student@example.com", "StrongPass1")
    assert not ok and "email" in message.lower()


def test_registration_validation_rules():
    errors = authentication.validate_registration("ab", "not-an-email", "short", "different")
    text = " ".join(errors)
    assert "Username" in text
    assert "valid email" in text
    assert "at least 8" in text
    assert "do not match" in text
    assert authentication.validate_registration("valid_name", "a@b.com", "Passw0rd", "Passw0rd") == []


def test_login_success_and_failure(user_id):
    user = authentication.authenticate("test_student", "StrongPass1")
    assert user and user["id"] == user_id
    assert authentication.authenticate("student@example.com", "StrongPass1")
    assert authentication.authenticate("test_student", "nope") is None
    assert authentication.authenticate("ghost", "StrongPass1") is None


def test_password_change(user_id):
    ok, message = authentication.change_password(user_id, "wrong", "NewPass123", "NewPass123")
    assert not ok
    ok, _ = authentication.change_password(user_id, "StrongPass1", "NewPass123", "NewPass123")
    assert ok
    assert authentication.authenticate("test_student", "NewPass123")


def test_profile_is_persisted(kb):
    stored = db.get_profile(kb.user_id)
    assert stored is not None
    assert stored["display_name"] == SAMPLE_PROFILE["display_name"]
    assert stored["answers"]["priorities"] == SAMPLE_PROFILE["priorities"]


def test_profile_update_replaces_answers(kb):
    updated = dict(SAMPLE_PROFILE)
    updated["display_name"] = "Renamed"
    updated["risk_tolerance"] = 90
    db.save_profile(kb.user_id, updated)
    stored = db.get_profile_answers(kb.user_id)
    assert stored["display_name"] == "Renamed"
    assert stored["risk_tolerance"] == 90
    assert db.count_personality_measurements(kb.user_id) == 1


def test_data_survives_a_new_connection(kb):
    path = db.get_db_path()
    assert path.exists()
    db.set_db_path(path)
    assert db.get_profile_answers(kb.user_id)["display_name"] == SAMPLE_PROFILE["display_name"]


def test_cascade_delete_removes_everything(kb):
    from agent import twin

    twin.generate_reply(kb, "What are my strongest qualities?")
    db.add_goal(kb.user_id, "Temporary goal")
    db.add_feedback(kb.user_id, 1, "correct") if db.get_decision(1, kb.user_id) else None

    db.delete_user(kb.user_id)

    tables = [
        "users", "user_profiles", "personality_scores", "user_preferences",
        "user_goals", "decision_scenarios", "decision_options",
        "decision_history", "user_feedback", "chat_history",
        "daily_plans", "daily_plan_items",
    ]
    for table in tables:
        rows = db.query(f"SELECT COUNT(*) AS c FROM {table}")
        assert rows[0]["c"] == 0, f"{table} still has rows after account deletion"


def test_export_contains_everything_but_never_the_password(kb):
    export = db.export_user_data(kb.user_id)
    payload = json.dumps(export)
    assert export["profile"]["display_name"] == SAMPLE_PROFILE["display_name"]
    assert "password_hash" not in payload
    assert export["account"]["username"] == "test_student"
