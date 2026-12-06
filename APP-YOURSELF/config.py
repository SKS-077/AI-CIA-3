"""Central configuration for APP YOURSELF.

Every tunable value of the agent lives here so that the behaviour can be
explained (and defended in a viva) from a single file.
"""

from __future__ import annotations

import os
from pathlib import Path

# ---------------------------------------------------------------------------
# Optional .env loading (the app must never crash when it is missing)
# ---------------------------------------------------------------------------
try:  # pragma: no cover - trivial
    from dotenv import load_dotenv

    load_dotenv()
except Exception:  # pragma: no cover
    pass


# ---------------------------------------------------------------------------
# Branding
# ---------------------------------------------------------------------------
APP_NAME = "APP YOURSELF"
APP_TAGLINE = "Discover Yourself. Digitise Yourself. Interact With Yourself."
APP_SUBTITLE = "What if you were an AI?"
VERSION = "1.0.0"

# ---------------------------------------------------------------------------
# Paths
# ---------------------------------------------------------------------------
BASE_DIR = Path(__file__).resolve().parent
DATA_DIR = BASE_DIR / "data"
DB_PATH = Path(os.getenv("APPYOURSELF_DB_PATH") or (DATA_DIR / "appyourself.db"))
SCHEMA_PATH = BASE_DIR / "database" / "schema.sql"
ASSETS_DIR = BASE_DIR / "assets"
LOGO_PATH = ASSETS_DIR / "logo.png"
TWIN_AVATAR_PATH = ASSETS_DIR / "avatar.png"

# ---------------------------------------------------------------------------
# Security
# ---------------------------------------------------------------------------
PBKDF2_ITERATIONS = 260_000
MIN_USERNAME_LENGTH = 3
MIN_PASSWORD_LENGTH = 8
MAX_LOGIN_ATTEMPTS = 5

# ---------------------------------------------------------------------------
# Decision engine
# ---------------------------------------------------------------------------
# Base weights of the weighted-sum model. The UI shows these, and the
# adaptive-learning module adjusts them from user feedback.
DEFAULT_CRITERION_WEIGHTS: dict[str, float] = {
    "preference_alignment": 0.30,
    "goal_alignment": 0.25,
    "risk_compatibility": 0.20,
    "priority_alignment": 0.15,
    "practicality": 0.10,
}

CRITERION_LABELS: dict[str, str] = {
    "preference_alignment": "Preference alignment",
    "goal_alignment": "Goal alignment",
    "risk_compatibility": "Risk compatibility",
    "priority_alignment": "Priority alignment",
    "practicality": "Practicality",
}

CRITERION_HELP: dict[str, str] = {
    "preference_alignment": "How closely the option matches your saved personality profile and tastes.",
    "goal_alignment": "Overlap between the option and your stored goals plus growth areas.",
    "risk_compatibility": "How well the option's risk level fits your measured risk tolerance.",
    "priority_alignment": "How much the option serves the priorities you ranked highest.",
    "practicality": "Effort, time cost and structure the option demands.",
}

CRITERION_MIN = 0.05
CRITERION_MAX = 0.45
LEARNING_RATE = 0.12

# ---------------------------------------------------------------------------
# Optional Gemini layer
# ---------------------------------------------------------------------------
GEMINI_API_KEY = (os.getenv("GEMINI_API_KEY") or "").strip()
GEMINI_MODEL = (os.getenv("GEMINI_MODEL") or "gemini-2.0-flash").strip()
GEMINI_ENABLED = bool(GEMINI_API_KEY)
GEMINI_ENDPOINT = "https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
GEMINI_TIMEOUT = 25

# ---------------------------------------------------------------------------
# Messaging
# ---------------------------------------------------------------------------
SIMULATION_DISCLAIMER = (
    "Simulation notice: this output is a probability-flavoured estimate built from "
    "the information you saved. It is not a clinical assessment and cannot perfectly "
    "predict human behaviour."
)

PROFILE_DISCLAIMER = (
    "This personality profile is a transparent, rule-based self-report analysis "
    "created for an academic AI project - not a clinically validated psychological test."
)

# ---------------------------------------------------------------------------
# Demo data
# ---------------------------------------------------------------------------
DEMO_USERNAME = "demo_twin"
DEMO_EMAIL = "demo@appyourself.local"
DEMO_PASSWORD = "DemoTwin#2026"
EMPTY_PROFILE_MARKERS = (None, "", [], {}, "Prefer not to say")
