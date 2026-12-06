"""MODULE 10 :: Settings and Privacy."""

from __future__ import annotations

import json

import streamlit as st

import config
from agent import llm
from agent.memory import KnowledgeBase
from database import db
from utils import authentication, helpers, session, styling


def _profile_tab(kb: KnowledgeBase, user: dict) -> None:
    with st.container(border=True):
        st.markdown("##### Account")
        col1, col2, col3 = st.columns(3)
        col1.metric("Username", user["username"])
        col2.metric("Member since", helpers.fmt_date(user.get("created_at")))
        col3.metric("Last sign-in", helpers.fmt_date(user.get("last_login")))
        st.caption("Profile answers are edited in **AI Identity Builder** - it pre-fills everything you saved.")

    with st.container(border=True):
        st.markdown("##### Change password")
        with st.form("password_form"):
            current = st.text_input("Current password", type="password", key="pw_current")
            new = st.text_input("New password", type="password", key="pw_new")
            confirm = st.text_input("Confirm new password", type="password", key="pw_confirm")
            submitted = st.form_submit_button("Update password")
        if submitted:
            ok, message = authentication.change_password(user["id"], current, new, confirm)
            if ok:
                st.success(message)
            else:
                st.error(message)

    with st.container(border=True):
        st.markdown("##### Stored profile")
        if kb.has_profile:
            st.markdown(f"**Name:** {kb.display_name} · **Archetype:** {kb.archetype}")
            st.markdown(
                "**Priorities:** " + (", ".join(kb.answers.get("priorities") or []) or "none saved")
            )
            st.markdown("**Goals:** " + ("; ".join(goal["title"] for goal in kb.goals) or "none saved"))
            st.progress(min(1.0, kb.completeness), text=f"Completeness {round(kb.completeness * 100)}%")
        else:
            st.info("No profile saved yet.")


def _behaviour_tab(kb: KnowledgeBase, user: dict) -> None:
    weights = kb.criterion_weights()

    with st.container(border=True):
        st.markdown("##### Decision criterion weights")
        st.caption(
            "These weights are the model's opinion of what matters when predicting your choices. "
            "Feedback adjusts them automatically; you can also set them deliberately."
        )
        columns = st.columns(2)
        values: dict[str, float] = {}
        for index, (key, weight) in enumerate(weights.items()):
            column = columns[index % 2]
            values[key] = column.slider(
                config.CRITERION_LABELS[key],
                min_value=config.CRITERION_MIN,
                max_value=config.CRITERION_MAX,
                value=round(float(weight), 2),
                step=0.01,
                key=f"weight_{key}",
                help=config.CRITERION_HELP[key],
            )
        save_col, reset_col = st.columns([1, 1])
        if save_col.button("Save weights", key="save_weights"):
            total = sum(values.values()) or 1.0
            normalised = {key: value / total for key, value in values.items()}
            db.set_preferences(user["id"], "criterion_weight", normalised)
            helpers.flash("Criterion weights saved and normalised to 100%.")
            st.rerun()
        if reset_col.button("Reset to defaults", key="reset_weights", type="secondary"):
            db.reset_preferences(user["id"])
            helpers.flash("Weights reset to the documented defaults.")
            st.rerun()
        st.caption("Saved weights are normalised so they always sum to 100%.")

    with st.container(border=True):
        st.markdown("##### Optional Gemini narrative layer")
        status = llm.status()
        if status["enabled"]:
            st.success(f"Enabled · model {status['model']}")
            st.caption(
                "Gemini only rewrites the grounded answer produced by the rule-based engine. "
                "It is instructed never to add facts. The API key is read from the environment and never stored "
                "in the database or shown here."
            )
        else:
            st.info(
                "Not configured. The application is fully functional with rule-based reasoning only. "
                "To enable it, set GEMINI_API_KEY in your .env file (see .env.example)."
            )

    with st.container(border=True):
        st.markdown("##### Reset the AI twin")
        st.caption(
            "Deletes the personality measurements, learned weights and facet signals. Your account, profile "
            "answers, goals and chat history are kept."
        )
        if st.checkbox("I want to reset the twin's learned model", key="confirm_reset_twin"):
            if st.button("Reset AI Twin", key="reset_twin"):
                db.reset_twin(user["id"])
                helpers.flash("Twin model reset. Re-open the Identity Builder and save to re-measure.")
                st.rerun()


def _privacy_tab(kb: KnowledgeBase, user: dict) -> None:
    with st.container(border=True):
        st.markdown("##### Export your data")
        st.caption(
            "A complete JSON export: account metadata (never the password hash), profile, personality scores, "
            "weights, goals, decisions, feedback and chat history."
        )
        payload = json.dumps(db.export_user_data(user["id"]), indent=2, ensure_ascii=False, default=str)
        st.download_button(
            "Download my data (JSON)",
            data=payload,
            file_name=f"app_yourself_{user['username']}.json",
            mime="application/json",
            key="export_btn",
        )

    with st.container(border=True):
        st.markdown("##### Delete conversation history")
        count = db.count_chat(user["id"])
        st.caption(f"{count} message(s) stored.")
        if st.checkbox("Delete every chat message", key="confirm_clear_chat"):
            if st.button("Delete conversation history", key="clear_chat"):
                removed = db.clear_chat(user["id"])
                helpers.flash(f"{removed} message(s) deleted.")
                st.rerun()

    with st.container(border=True):
        st.markdown("##### Delete decision history")
        decisions = db.count_decisions(user["id"])
        st.caption(f"{decisions} saved simulation(s) and their feedback.")
        if st.checkbox("Delete every decision and its feedback", key="confirm_clear_decisions"):
            if st.button("Delete decision history", key="clear_decisions"):
                removed = db.delete_decisions(user["id"])
                helpers.flash(f"{removed} decision(s) deleted.")
                st.rerun()

    with st.container(border=True):
        st.markdown("##### Delete account")
        st.caption(
            "This permanently deletes the account and every related row via SQLite cascading foreign keys: "
            "profile, personality scores, weights, goals, scenarios, options, decisions, feedback and chat."
        )
        confirmation = st.text_input('Type DELETE to confirm', key="delete_confirm")
        if st.button("Delete my account and all data", key="delete_account", type="secondary"):
            if confirmation.strip() != "DELETE":
                st.error("Type DELETE exactly to confirm.")
            else:
                db.delete_user(user["id"])
                session.logout()
                st.rerun()

    st.caption(
        "API keys live in environment variables / .env only. The database stores a PBKDF2-SHA256 password hash "
        "with a per-user salt - never the password itself."
    )


def render() -> None:
    user = session.current_user()
    if not user:
        st.stop()
        return
    kb = KnowledgeBase(user["id"])

    styling.page_header(
        "Module 10",
        "Settings & Privacy",
        "Control the model, export everything you saved, or remove it completely. Nothing leaves this machine "
        "unless you configure the optional Gemini layer.",
    )

    profile_tab, behaviour_tab, privacy_tab = st.tabs(["Profile", "AI behaviour", "Privacy & data"])
    with profile_tab:
        _profile_tab(kb, user)
    with behaviour_tab:
        _behaviour_tab(kb, user)
    with privacy_tab:
        _privacy_tab(kb, user)
