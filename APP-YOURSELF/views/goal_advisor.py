"""MODULE 8 :: AI Goal Advisor."""

from __future__ import annotations

import streamlit as st

from agent import recommendation as rec
from agent.memory import KnowledgeBase
from database import db
from utils import helpers, session, styling

CATEGORIES = [
    "Personal", "Career", "Study", "Health", "Productivity",
    "Financial security", "Relationships", "Learning",
]
HORIZONS = ["This week", "This month", "This semester", "This year"]


def render() -> None:
    user = session.current_user()
    if not user:
        st.stop()
        return
    uid = user["id"]
    kb = KnowledgeBase(uid)

    styling.page_header(
        "Module 08",
        "AI Goal Advisor",
        "Recommendations fired by rules over your saved profile - each one shows the evidence that produced it. "
        "Accept a suggestion and it becomes a tracked goal.",
    )

    if not helpers.require_profile(kb, "goal recommendations"):
        return

    snapshot = rec.goal_snapshot(kb)
    styling.stat_cards(
        [
            {"label": "Active goals", "value": snapshot["active"], "note": "currently tracked"},
            {"label": "Completed", "value": snapshot["done"], "note": "marked done"},
            {
                "label": "Average progress",
                "value": f"{snapshot['average_progress']}%" if snapshot["average_progress"] is not None else "—",
                "note": "across active goals",
            },
            {"label": "Priorities mapped", "value": len(kb.answers.get("priorities") or []), "note": "ranked in your profile"},
        ]
    )

    st.write("")
    recommendations_tab, goals_tab = st.tabs(["Recommendations", "My goals"])

    with recommendations_tab:
        recommendations = rec.recommend_goals(kb, limit=6)
        if not recommendations:
            st.info(
                "No further recommendations right now - your saved goals already cover the rules that fired. "
                "Add more detail to your profile to unlock others."
            )
        for item in recommendations:
            with st.container(border=True):
                header_left, header_right = st.columns([3, 1])
                with header_left:
                    st.markdown(f"**{item['title']}**")
                    st.caption(f"{item['category']} · {item['horizon']}")
                with header_right:
                    st.markdown(
                        f'<div style="text-align:right;font-family:Sora,sans-serif;color:#A78BFA;'
                        f'font-size:1.05rem;">{item["match"]}%</div>'
                        '<div class="ay-small" style="text-align:right;">match</div>',
                        unsafe_allow_html=True,
                    )
                st.markdown(item["rationale"])
                st.markdown(
                    f'<p class="ay-small">Evidence: {styling.esc(item["evidence"])}</p>',
                    unsafe_allow_html=True,
                )
                st.markdown(f"**First step:** {item['first_step']}")
                if st.button("Add to my goals", key=f"add_{item['id']}"):
                    db.add_goal(
                        uid,
                        item["title"],
                        category=item["category"],
                        horizon=item["horizon"],
                        rationale=item["rationale"],
                        source="advisor",
                    )
                    helpers.flash(f"Goal added: {item['title']}")
                    st.rerun()

    with goals_tab:
        with st.container(border=True):
            st.markdown("##### Add a goal")
            with st.form("add_goal_form"):
                title = st.text_input("Goal title", key="ga_title", placeholder="Ship my portfolio site")
                col1, col2 = st.columns(2)
                category = col1.selectbox("Category", CATEGORIES, key="ga_category")
                horizon = col2.selectbox("Horizon", HORIZONS, key="ga_horizon")
                rationale = st.text_area("Why this matters", key="ga_rationale", height=70)
                created = st.form_submit_button("Add goal")
            if created:
                if len(title.strip()) < 3:
                    st.error("Give the goal a title with at least 3 characters.")
                else:
                    db.add_goal(uid, title.strip(), category=category, horizon=horizon, rationale=rationale.strip())
                    helpers.flash(f"Goal added: {title.strip()}")
                    st.rerun()

        goals = db.get_goals(uid)
        if not goals:
            st.info("No goals stored yet. Add one above or accept a recommendation.")
        else:
            with st.container(border=True):
                st.markdown("##### Progress overview")
                fig_labels = [goal["title"] for goal in goals]
                fig_values = [int(goal["progress"]) for goal in goals]
                st.plotly_chart(
                    styling.horizontal_bar(fig_labels, fig_values),
                    key="goal_bar",
                    config={"displayModeBar": False},
                )

            for goal in goals:
                with st.container(border=True):
                    st.markdown(
                        f"**{goal['title']}**  \n"
                        f'<span class="ay-small">{styling.esc(goal.get("category") or "Personal")} · '
                        f'{styling.esc(goal.get("horizon") or "")} · source: {styling.esc(goal.get("source"))}</span>',
                        unsafe_allow_html=True,
                    )
                    if goal.get("rationale"):
                        st.caption(goal["rationale"])
                    columns = st.columns([2.2, 1.3, 0.9])
                    progress = columns[0].slider(
                        "Progress", 0, 100, int(goal["progress"]),
                        key=f"gp_{goal['id']}", label_visibility="collapsed",
                    )
                    statuses = ["active", "done", "abandoned"]
                    status = columns[1].selectbox(
                        "Status", statuses,
                        index=statuses.index(goal["status"]) if goal["status"] in statuses else 0,
                        key=f"gs_{goal['id']}", label_visibility="collapsed",
                    )
                    if columns[2].button("Save", key=f"gsave_{goal['id']}"):
                        db.update_goal(goal["id"], uid, progress=progress, status=status)
                        helpers.flash("Goal updated.")
                        st.rerun()
                    if st.button("Delete goal", key=f"gdel_{goal['id']}", type="secondary"):
                        db.delete_goal(goal["id"], uid)
                        helpers.flash("Goal deleted.")
                        st.rerun()
