"""MODULE 1 :: personalised dashboard."""

from __future__ import annotations

import streamlit as st

import config
from agent import daily_plan as plan_agent
from agent.memory import KnowledgeBase
from database import db
from utils import helpers, session, styling


def _activity_row(item: dict) -> str:
    icon = {"chat": "💬", "decision": "⚖️", "feedback": "🧠"}.get(item.get("kind"), "•")
    return (
        '<div style="display:flex;gap:.6rem;padding:.45rem 0;border-bottom:1px solid rgba(124,88,255,.10);">'
        f'<div style="font-size:1rem;">{icon}</div>'
        '<div style="flex:1;">'
        f'<div style="font-size:.84rem;color:#DCE1FA;">{styling.esc(item.get("text"))}</div>'
        f'<div class="ay-small">{styling.esc(helpers.fmt_datetime(item.get("at")))}'
        f'{" · " + styling.esc(item.get("tag")) if item.get("tag") else ""}</div>'
        "</div></div>"
    )


def render() -> None:
    user = session.current_user()
    if not user:
        st.stop()
        return
    uid = user["id"]
    kb = KnowledgeBase(uid)

    styling.page_header(
        "Overview",
        f"Welcome back, {kb.display_name}",
        "Your twin's current read of you, what it has learned so far, and what it would focus on today.",
    )

    if helpers.is_demo_user(user):
        st.info(
            "**Demo account.** Every value here - profile answers, goals, chat turns and decisions - is "
            "clearly labelled sample data created for demonstration."
        )

    if not kb.has_profile:
        st.markdown("### Let's build your digital twin")
        styling.grid(
            [
                styling.info_card("1 · Fill the questionnaire", "21 signals about your personality, habits, preferences, risk and goals."),
                styling.info_card("2 · Get analysed", "Eight transparent dimensions with the contribution of every answer."),
                styling.info_card("3 · Simulate decisions", "Weighted scoring over your own profile, with a full explanation."),
                styling.info_card("4 · Teach it", "Your feedback adjusts the criterion weights and is stored for next time."),
            ],
            columns=2,
        )
        st.info("Open **AI Identity Builder** in the sidebar to start.")
        return

    interactions = db.count_chat(uid)
    decisions = db.count_decisions(uid)
    feedback = db.feedback_stats(uid)
    goals = db.goal_summary(uid)
    today_plan = plan_agent.ensure_today(uid, kb)
    plan_stats = plan_agent.summary(today_plan)
    plan_streak = plan_agent.streak(uid)

    styling.stat_cards(
        [
            {"label": "Chat interactions", "value": interactions, "note": "messages stored in SQLite"},
            {"label": "Decisions simulated", "value": decisions, "note": "full evaluations saved"},
            {
                "label": "Agreement rate",
                "value": f"{round(feedback['agreement'] * 100)}%" if feedback["agreement"] is not None else "—",
                "note": f"{feedback['total']} feedback round(s)",
            },
            {
                "label": "Active goals",
                "value": goals["active"],
                "note": (
                    f"{round(goals['avg_progress'])}% average progress"
                    if goals["avg_progress"] is not None
                    else "no progress recorded"
                ),
            },
        ]
    )

    st.write("")
    left, right = st.columns([1.12, 1], gap="large")

    with left:
        with st.container(border=True):
            st.markdown("##### Personality fingerprint")
            if kb.has_scores:
                st.plotly_chart(
                    styling.radar_figure(kb.scores), key="dash_radar", config={"displayModeBar": False}
                )
            else:
                st.info("No personality measurement yet. Save the Identity Builder to generate it.")

        with st.container(border=True):
            st.markdown("##### Recent AI activity")
            activity = db.recent_activity(uid, limit=6)
            if not activity:
                st.caption("Nothing yet. Ask your twin something in **Twin Chat**, or run a **Decision Simulator** scenario.")
            else:
                st.markdown("".join(_activity_row(item) for item in activity), unsafe_allow_html=True)

    with right:
        with st.container(border=True):
            styling.avatar(helpers.initials(kb.display_name))
            st.markdown(
                f'<div style="margin-top:.7rem;font-family:Sora,sans-serif;font-size:1.15rem;color:#F2F0FF;">'
                f"{styling.esc(kb.display_name)}</div>"
                f'<div class="ay-small" style="margin-bottom:.5rem;">{styling.esc(kb.archetype)}</div>'
                + styling.chips(
                    [
                        kb.communication_style,
                        kb.answers.get("motivation") or "motivation unset",
                        kb.answers.get("work_environment") or "environment unset",
                    ]
                ),
                unsafe_allow_html=True,
            )
            summary = (kb.analysis or {}).get("summary") or "Save your profile to generate a written summary."
            st.markdown(f'<p class="ay-muted" style="margin-top:.7rem;">{styling.esc(summary)}</p>', unsafe_allow_html=True)

        with st.container(border=True):
            st.markdown("##### Profile completeness")
            st.progress(min(1.0, kb.completeness), text=f"{round(kb.completeness * 100)}% of the questionnaire is filled")
            st.caption(
                f"{len(kb.scores)} personality dimensions · {len(kb.goals)} goals · "
                f"{feedback['total']} learning round(s)"
            )
            st.caption(
                "Gemini narrative layer: "
                + ("enabled" if config.GEMINI_ENABLED else "not configured (rule-based reasoning is fully active)")
            )

        with st.container(border=True):
            st.markdown("##### Today's plan")
            st.caption(
                f"{plan_stats['done']} of {plan_stats['total']} complete · "
                f"{plan_streak}-day streak · manage it in **Daily Plan**"
            )
            for item in today_plan["items"][:5]:
                icon = "✓" if item["done"] else "○"
                color = "#34D399" if item["done"] else "#8E97BD"
                st.markdown(
                    f'<div style="display:flex;gap:.5rem;margin-bottom:.45rem;">'
                    f'<div style="color:{color};font-weight:700;">{icon}</div>'
                    f'<div><div style="font-size:.84rem;color:#E3E7FF;">{styling.esc(item["title"])}</div>'
                    f'<div class="ay-small">{styling.esc((item.get("reason") or "")[:96])}</div></div></div>',
                    unsafe_allow_html=True,
                )

    if goals["goals"]:
        st.write("")
        with st.container(border=True):
            st.markdown("##### Goal progress")
            for goal in goals["goals"][:5]:
                st.progress(
                    int(goal["progress"]) / 100,
                    text=f"{goal['title']} — {goal['progress']}% ({goal['status']})",
                )

    st.caption(config.SIMULATION_DISCLAIMER)
