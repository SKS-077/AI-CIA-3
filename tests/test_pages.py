"""Headless render tests: every page must execute without an exception.

Streamlit's own AppTest runner executes each page module exactly as the server
would, against the same SQLite database used by the other tests.
"""

from __future__ import annotations

import pytest
from streamlit.testing.v1 import AppTest

from agent import twin
from agent.decision_engine import simulate
from agent.memory import KnowledgeBase
from agent.perception import EXAMPLE_SCENARIOS
from database import db

HARNESS = """
import sys
sys.path.insert(0, r"{root}")
import streamlit as st
from views import {module}
{module}.render()
"""

PAGES = [
    "dashboard",
    "daily_plan",
    "identity_builder",
    "personality",
    "digital_twin",
    "twin_chat",
    "decision_simulator",
    "goal_advisor",
    "analytics",
    "settings",
]


@pytest.fixture()
def seeded_user(kb):
    """A profile plus one chat turn and one saved decision."""
    twin.generate_reply(kb, "What are my strongest qualities?")
    example = EXAMPLE_SCENARIOS[0]
    result = simulate(kb, example["text"], example["options"], example["type"], example["urgency"])
    payload = [{"label": option["label"], "facets": option["facets"]} for option in result["options"]]
    db.save_decision(kb.user_id, example["text"], result["scenario_type"], result["urgency"], payload, result)
    return kb.user_id


@pytest.mark.parametrize("module", PAGES)
def test_page_renders(module, seeded_user, tmp_path, request):
    root = request.config.rootpath
    harness = tmp_path / f"run_{module}.py"
    harness.write_text(HARNESS.format(root=str(root).replace("\\", "\\\\"), module=module), encoding="utf-8")

    app = AppTest.from_file(str(harness), default_timeout=60)
    app.run()
    app.session_state["user_id"] = seeded_user
    app.session_state["username"] = "test_student"
    app.run()

    assert not app.exception, f"{module} raised: {[str(e.value) for e in app.exception]}"
    assert app.markdown or app.title or app.tabs, f"{module} rendered nothing"


def test_auth_screen_renders(tmp_path, request):
    root = request.config.rootpath
    harness = tmp_path / "run_app.py"
    harness.write_text(
        f'import sys\nsys.path.insert(0, r"{root}")\nimport runpy\nrunpy.run_path(r"{root / "app.py"}", run_name="__main__")\n',
        encoding="utf-8",
    )
    app = AppTest.from_file(str(harness), default_timeout=60)
    app.run()
    assert not app.exception, f"landing page raised: {[str(e.value) for e in app.exception]}"
    rendered = " ".join(element.value for element in app.markdown)
    assert "YOURSELF" in rendered.upper()
