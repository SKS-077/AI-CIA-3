"""MODULE 9 :: AI Analytics Dashboard."""

from __future__ import annotations

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

import config
from agent import daily_plan as plan_agent
from agent import learning
from agent.knowledge import FACET_LABELS
from agent.memory import KnowledgeBase
from database import db
from utils import helpers, session, styling


def _decision_dates(decisions: list[dict]) -> pd.DataFrame:
    rows = [
        {"date": helpers.fmt_date(row["created_at"]), "confidence": round(float(row["confidence"]) * 100)}
        for row in decisions
    ]
    if not rows:
        return pd.DataFrame(columns=["date", "decisions", "confidence"])
    frame = pd.DataFrame(rows)
    grouped = frame.groupby("date").agg(decisions=("date", "size"), confidence=("confidence", "mean")).reset_index()
    return grouped


def _selected_facets(decisions: list[dict]) -> list[tuple[str, float]]:
    counts: dict[str, float] = {}
    for row in decisions:
        result = row.get("result") or {}
        winner = result.get("winner")
        for option in result.get("options", []):
            if option.get("label") != winner:
                continue
            for facet, strength in (option.get("facets") or {}).items():
                counts[facet] = counts.get(facet, 0.0) + float(strength)
    ordered = sorted(counts.items(), key=lambda item: item[1], reverse=True)[:6]
    return [(FACET_LABELS.get(key, key), value) for key, value in ordered]


def render() -> None:
    user = session.current_user()
    if not user:
        st.stop()
        return
    uid = user["id"]
    kb = KnowledgeBase(uid)

    styling.page_header(
        "Module 09",
        "AI Analytics Dashboard",
        "Everything measured from stored data. When there is not enough data for a chart, the app says so "
        "instead of drawing an empty or misleading one.",
    )

    if not helpers.require_profile(kb, "the analytics dashboard"):
        return

    interactions = db.count_chat(uid)
    decisions = db.get_decisions(uid, limit=100)
    feedback = db.feedback_stats(uid)
    goals = db.goal_summary(uid)

    styling.stat_cards(
        [
            {"label": "Messages", "value": interactions, "note": "chat history rows"},
            {"label": "Decisions", "value": len(decisions), "note": "saved evaluations"},
            {
                "label": "Agreement",
                "value": f"{round(feedback['agreement'] * 100)}%" if feedback["agreement"] is not None else "—",
                "note": f"{feedback['total']} feedback round(s)",
            },
            {
                "label": "Goal progress",
                "value": f"{round(goals['avg_progress'])}%" if goals["avg_progress"] is not None else "—",
                "note": f"{goals['active']} active goal(s)",
            },
        ]
    )

    if feedback["total"] == 0:
        st.info(
            "No feedback yet, so agreement and learning charts are intentionally hidden - "
            "an agreement rate needs at least one verdict."
        )
    elif feedback["total"] < 3:
        st.caption(
            f"Agreement is based on only {feedback['total']} verdict(s); treat it as an early signal, not a rate."
        )

    st.write("")
    col1, col2 = st.columns(2, gap="large")

    with col1:
        with st.container(border=True):
            st.markdown("##### Personality profile")
            if kb.has_scores:
                st.plotly_chart(
                    styling.radar_figure(kb.scores), key="an_radar", config={"displayModeBar": False}
                )
            else:
                st.info("No personality measurement stored.")

        with st.container(border=True):
            st.markdown("##### Criterion weights in use")
            weights = kb.criterion_weights()
            ordered = sorted(weights.items(), key=lambda item: item[1], reverse=True)
            st.plotly_chart(
                styling.horizontal_bar(
                    [config.CRITERION_LABELS[key] for key, _ in ordered],
                    [value * 100 for _, value in ordered],
                ),
                key="an_weights",
                config={"displayModeBar": False},
            )
            st.caption(
                "Defaults are 30/25/20/15/10. Weights shift only when you give feedback on a prediction."
            )

    with col2:
        with st.container(border=True):
            st.markdown("##### Decision agreement")
            if feedback["total"]:
                st.plotly_chart(
                    styling.donut(feedback["agreement"] or 0, "agreement", "predicted correctly"),
                    key="an_donut",
                    config={"displayModeBar": False},
                )
                st.caption(
                    f"{feedback['correct']} correct · {feedback['incorrect']} incorrect · "
                    f"{feedback['different']} different choice"
                )
            else:
                st.caption("Hidden until at least one prediction has been reviewed.")

        with st.container(border=True):
            st.markdown("##### Simulations over time")
            if decisions:
                dates = _decision_dates(decisions)
                fig = go.Figure(
                    go.Bar(
                        x=dates["date"],
                        y=dates["decisions"],
                        marker=dict(color=styling.VIOLET, line=dict(width=0)),
                        hovertemplate="%{x}: %{y} simulation(s)<extra></extra>",
                    )
                )
                fig.update_layout(height=260)
                st.plotly_chart(styling.style_fig(fig), key="an_dates", config={"displayModeBar": False})
                st.caption(f"Average confidence: {round(float(pd.Series([row['confidence'] for row in decisions]).mean()) * 100)}%")
            else:
                st.caption("No simulations yet. Run one in the Decision Simulator.")

    st.write("")
    col3, col4 = st.columns(2, gap="large")

    with col3:
        with st.container(border=True):
            st.markdown("##### Most selected preferences")
            if decisions:
                facets = _selected_facets(decisions)
                if facets:
                    st.plotly_chart(
                        styling.horizontal_bar([label for label, _ in facets], [value * 100 for _, value in facets]),
                        key="an_facets",
                        config={"displayModeBar": False},
                    )
                    st.caption("Facet strength summed across the winning option of every saved decision.")
                else:
                    st.caption("The winning options did not carry measurable facets.")
            else:
                st.caption("Appears after your first saved decision.")

    with col4:
        with st.container(border=True):
            st.markdown("##### Adaptive learning curve")
            if feedback["total"]:
                curve = learning.simulate_learning_curve(uid)
                frame = pd.DataFrame(curve)
                fig = go.Figure()
                for key in config.DEFAULT_CRITERION_WEIGHTS:
                    fig.add_trace(
                        go.Scatter(
                            x=frame["event"],
                            y=frame[key] * 100,
                            mode="lines+markers",
                            name=config.CRITERION_LABELS[key],
                            line=dict(width=2),
                            hovertemplate="round %{x}: %{y:.1f}%<extra></extra>",
                        )
                    )
                fig.update_layout(height=300, xaxis_title="feedback round", yaxis_title="weight %")
                st.plotly_chart(styling.style_fig(fig), key="an_learning", config={"displayModeBar": False})
                st.caption("Each point is the weight vector after one feedback event.")
            else:
                st.caption("Hidden until you review a prediction - there is nothing learned yet.")

    st.write("")
    with st.container(border=True):
        st.markdown("##### Goal progress")
        if goals["goals"]:
            st.plotly_chart(
                styling.horizontal_bar(
                    [goal["title"] for goal in goals["goals"]],
                    [int(goal["progress"]) for goal in goals["goals"]],
                ),
                key="an_goals",
                config={"displayModeBar": False},
            )
        else:
            st.caption("No goals stored yet.")

    st.write("")
    with st.container(border=True):
        st.markdown("##### Daily plan consistency")
        plans = db.recent_plans(uid, limit=7)
        if plans:
            ordered = list(reversed(plans))
            values = [
                round(plan["done"] / plan["total"] * 100) if plan["total"] else 0
                for plan in ordered
            ]
            fig = go.Figure(
                go.Bar(
                    x=[plan["plan_date"][5:] for plan in ordered],
                    y=values,
                    marker=dict(color=styling.GREEN, line=dict(width=0)),
                    hovertemplate="%{x}: %{y}% complete<extra></extra>",
                )
            )
            fig.update_layout(height=240, yaxis=dict(range=[0, 100]))
            st.plotly_chart(styling.style_fig(fig), key="an_plans", config={"displayModeBar": False})
            st.caption(
                f"Current streak: {plan_agent.streak(uid)} day(s). A day counts when every item on "
                "that day's plan was completed."
            )
        else:
            st.caption("No daily plans stored yet - generate one in **Daily Plan**.")

    st.write("")
    with st.container(border=True):
        st.markdown("##### Recent AI activity")
        activity = db.recent_activity(uid, limit=12)
        if activity:
            frame = pd.DataFrame(
                [
                    {
                        "When": helpers.fmt_datetime(item["at"]),
                        "Type": item["kind"],
                        "Detail": item["text"],
                        "Tag": item.get("tag") or "",
                    }
                    for item in activity
                ]
            )
            st.dataframe(frame, hide_index=True)
        else:
            st.caption("No activity recorded yet.")
