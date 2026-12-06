"""EXTENSION MODULE :: Daily Plan (persistent, checkable, speakable)."""

from __future__ import annotations

from datetime import date

import pandas as pd
import streamlit as st

from agent import daily_plan
from agent.memory import KnowledgeBase
from database import db
from utils import helpers, session, styling, voice

KIND_TONES = {"goal": "", "priority": "cyan", "advisor": "amber", "custom": "green"}


def _history_frame(user_id: int) -> pd.DataFrame:
    plans = db.recent_plans(user_id, limit=7)
    rows = []
    for plan in reversed(plans):
        pct = round(plan["done"] / plan["total"] * 100) if plan["total"] else 0
        rows.append(
            {
                "Date": plan["plan_date"],
                "Done": plan["done"],
                "Items": plan["total"],
                "Completion": f"{pct}%",
            }
        )
    return pd.DataFrame(rows)


def render() -> None:
    user = session.current_user()
    if not user:
        st.stop()
        return
    uid = user["id"]
    kb = KnowledgeBase(uid)

    styling.page_header(
        "Extension module",
        "Daily Plan",
        "A persistent, checkable plan generated from your goals and priorities. "
        "Unlike a suggestion card, it is stored per day, survives a restart and feeds goal progress.",
    )

    if not helpers.require_profile(kb, "the daily plan"):
        return

    plan = daily_plan.ensure_today(uid, kb)
    stats = daily_plan.summary(plan)
    streak_count = daily_plan.streak(uid)
    carried = sum(1 for item in plan["items"] if (item.get("reason") or "").startswith("Carried over"))

    styling.stat_cards(
        [
            {"label": "Today", "value": f"{stats['done']}/{stats['total']}", "note": "items checked off"},
            {"label": "Completion", "value": f"{round(stats['pct'] * 100)}%", "note": "of today's plan"},
            {"label": "Streak", "value": streak_count, "note": "consecutive complete days"},
            {"label": "Carried over", "value": carried, "note": "unfinished from last time"},
        ]
    )

    left, right = st.columns([1.25, 1], gap="large")

    with left:
        with st.container(border=True):
            st.markdown(f"##### Today · {date.today().strftime('%d %b %Y')}")
            if not plan["items"]:
                st.info("No items yet. Use **Rebuild today's plan** to generate them.")
            for item in plan["items"]:
                checked = st.checkbox(
                    item["title"], value=item["done"], key=f"dp_item_{item['id']}"
                )
                tone = KIND_TONES.get(item["kind"], "")
                st.markdown(
                    f'<div style="margin:-.4rem 0 .6rem 1.7rem;">'
                    f'<span class="ay-chip {tone}">{styling.esc(daily_plan.KIND_LABELS.get(item["kind"], "Item"))}</span>'
                    f'<span class="ay-small">{styling.esc(item.get("reason") or "")}</span>'
                    f'{"<br><span class=\'ay-small\'>Checking this off also advances the linked goal by "
                       + str(daily_plan.GOAL_PROGRESS_STEP) + "% on the Goal Advisor.</span>" if item.get("goal_id") else ""}'
                    "</div>",
                    unsafe_allow_html=True,
                )
                if item["kind"] == "custom":
                    if st.button("Remove", key=f"dp_del_{item['id']}", type="secondary"):
                        db.delete_plan_item(item["id"], uid)
                        helpers.flash("Item removed from today's plan.")
                        st.rerun()
                if checked != item["done"]:
                    daily_plan.toggle(uid, item["id"], checked)
                    st.rerun()

        with st.container(border=True):
            st.markdown("##### Add your own item")
            with st.form("dp_add_form"):
                title = st.text_input(
                    "What else belongs in today?", key="dp_new_title",
                    placeholder="e.g. Email the professor about the extension",
                )
                if st.form_submit_button("Add item") and title.strip():
                    daily_plan.add_custom(uid, title.strip())
                    helpers.flash("Item added to today's plan.")
                    st.rerun()

    with right:
        with st.container(border=True):
            st.markdown("##### Progress")
            st.plotly_chart(
                styling.donut(stats["pct"], "complete", "today's plan"),
                key="dp_donut",
                config={"displayModeBar": False},
            )
            if stats["total"]:
                st.caption(
                    f"{stats['done']} of {stats['total']} done"
                    + (f" · {stats['remaining']} remaining" if stats["remaining"] else " · plan complete")
                )

        with st.container(border=True):
            st.markdown("##### Spoken briefing")
            briefing_text = daily_plan.briefing(plan, kb, streak_count)
            st.markdown(
                f'<p class="ay-muted" style="font-size:.85rem;">{styling.esc(briefing_text)}</p>',
                unsafe_allow_html=True,
            )
            if voice.available():
                voice.speak_button(briefing_text, label="🔊 Speak my briefing")
                st.caption(
                    "Speech is produced by your browser; nothing is uploaded. Chrome, Edge and Safari "
                    "have the most reliable voices."
                )

        with st.container(border=True):
            st.markdown("##### Rebuild")
            st.caption(
                "Replaces unfinished items with a fresh generation from your current goals and priorities. "
                "Completed items are kept."
            )
            if st.button("Rebuild today's plan", type="secondary", key="dp_rebuild"):
                added = daily_plan.regenerate(uid, kb)
                helpers.flash(f"Plan rebuilt - {added} new item(s) added.")
                st.rerun()

        with st.container(border=True):
            st.markdown("##### Last 7 days")
            history = _history_frame(uid)
            if history.empty:
                st.caption("No plan history yet.")
            else:
                st.dataframe(history, hide_index=True)

    st.caption(
        "The plan comes from your saved goals, ranked priorities and advisor rules. It is a planning aid, "
        "not a prediction about your day - adjust it whenever reality differs."
    )
