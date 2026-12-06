"""Streamlit session helpers (login state only - credentials live in SQLite)."""

from __future__ import annotations

import streamlit as st

import config
from database import db


def current_user() -> dict | None:
    user_id = st.session_state.get("user_id")
    if not user_id:
        return None
    user = db.get_user(int(user_id))
    if not user:
        st.session_state.pop("user_id", None)
        st.session_state.pop("username", None)
        return None
    return user


def login(user: dict) -> None:
    st.session_state["user_id"] = int(user["id"])
    st.session_state["username"] = user["username"]


def logout() -> None:
    for key in ("user_id", "username", "last_decision", "pending_prompt", "form_revision"):
        st.session_state.pop(key, None)


def is_demo() -> bool:
    return st.session_state.get("username") == config.DEMO_USERNAME
