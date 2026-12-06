"""Credential management: PBKDF2-SHA256 hashing, validation and login.

Passwords are never stored or logged in plain text. Each hash embeds its own
salt and iteration count so the cost can be raised later without breaking
existing accounts.
"""

from __future__ import annotations

import hashlib
import hmac
import os
import re
from typing import Any, Iterable

import config
from database import db

_EMAIL_RE = re.compile(r"^[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}$")
_USERNAME_RE = re.compile(r"^[A-Za-z0-9_.-]+$")
_ALGO = "pbkdf2_sha256"


# ---------------------------------------------------------------------------
# Hashing
# ---------------------------------------------------------------------------
def hash_password(password: str, iterations: int | None = None) -> str:
    iterations = iterations or config.PBKDF2_ITERATIONS
    salt = os.urandom(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, iterations)
    return f"{_ALGO}${iterations}${salt.hex()}${digest.hex()}"


def verify_password(password: str, stored: str) -> bool:
    if not password or not stored:
        return False
    try:
        algo, iterations, salt_hex, digest_hex = stored.split("$")
        if algo != _ALGO:
            return False
        digest = hashlib.pbkdf2_hmac(
            "sha256", password.encode("utf-8"), bytes.fromhex(salt_hex), int(iterations)
        )
        return hmac.compare_digest(digest.hex(), digest_hex)
    except (ValueError, TypeError):
        return False


# ---------------------------------------------------------------------------
# Validation
# ---------------------------------------------------------------------------
def validate_registration(
    username: str, email: str, password: str, confirm: str
) -> list[str]:
    errors: list[str] = []
    username = (username or "").strip()
    email = (email or "").strip()

    if len(username) < config.MIN_USERNAME_LENGTH:
        errors.append(f"Username must be at least {config.MIN_USERNAME_LENGTH} characters.")
    elif len(username) > 32:
        errors.append("Username must be 32 characters or fewer.")
    elif not _USERNAME_RE.match(username):
        errors.append("Username may only contain letters, numbers, dots, dashes and underscores.")

    if not email:
        errors.append("Email is required.")
    elif not _EMAIL_RE.match(email):
        errors.append("Please enter a valid email address.")

    if len(password or "") < config.MIN_PASSWORD_LENGTH:
        errors.append(f"Password must be at least {config.MIN_PASSWORD_LENGTH} characters.")
    elif not re.search(r"[A-Za-z]", password or "") or not re.search(r"[0-9]", password or ""):
        errors.append("Password must include at least one letter and one number.")
    if password != confirm:
        errors.append("The two passwords do not match.")

    return errors


def validate_login(identifier: str, password: str) -> list[str]:
    errors: list[str] = []
    if not (identifier or "").strip():
        errors.append("Enter your username or email.")
    if not password:
        errors.append("Enter your password.")
    return errors


# ---------------------------------------------------------------------------
# Account operations
# ---------------------------------------------------------------------------
def register_user(username: str, email: str, password: str) -> tuple[bool, str]:
    """Return (success, message). Message is a user id string on success."""
    username = (username or "").strip()
    email = (email or "").strip().lower()
    if db.query_one("SELECT id FROM users WHERE username = ?", (username,)):
        return False, "That username is already taken."
    if db.query_one("SELECT id FROM users WHERE email = ?", (email,)):
        return False, "An account already exists with that email."
    try:
        user_id = db.create_user(username, email, hash_password(password))
    except Exception as exc:  # pragma: no cover - defensive
        return False, f"Could not create the account: {exc}"
    return True, str(user_id)


def authenticate(identifier: str, password: str) -> dict | None:
    user = db.get_user_by_identifier(identifier or "")
    if not user:
        # Still run a hash to keep response timing similar for unknown users.
        verify_password(password or "", hash_password("decoy-value", iterations=120_000))
        return None
    if not verify_password(password or "", user["password_hash"]):
        return None
    db.update_last_login(user["id"])
    return db.get_user(user["id"])


def change_password(user_id: int, current: str, new: str, confirm: str) -> tuple[bool, str]:
    user = db.get_user(user_id)
    if not user or not verify_password(current, user["password_hash"]):
        return False, "Your current password is not correct."
    if len(new or "") < config.MIN_PASSWORD_LENGTH:
        return False, f"New password must be at least {config.MIN_PASSWORD_LENGTH} characters."
    if new != confirm:
        return False, "The new passwords do not match."
    db.execute("UPDATE users SET password_hash = ? WHERE id = ?", (hash_password(new), user_id))
    return True, "Password updated."


def purge_users(ids: Iterable[int]) -> None:  # pragma: no cover - maintenance helper
    for user_id in ids:
        db.delete_user(int(user_id))
