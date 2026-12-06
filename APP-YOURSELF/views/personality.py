"""MODULE 3 :: AI Personality Analyzer."""

from __future__ import annotations

import pandas as pd
import streamlit as st

import config
from agent import personality_analyzer as pa
from agent.memory import KnowledgeBase
from database import db
from utils import helpers, session, styling


def _dimension_cards(scores: dict[str, float]) -> None:
    cells = []
    for dim in pa.DIMENSIONS:
        value = float(scores.get(dim["key"], 0.0))
        cells.append(
            '<div class="ay-card" style="padding:.85rem .95rem;">'
            '<div style="display:flex;justify-content:space-between;align-items:baseline;">'
            f'<span style="font-size:.72rem;color:#9AA3C7;letter-spacing:.08em;text-transform:uppercase;">'
            f'{styling.esc(dim["label"])}</span>'
            f'<span style="font-family:Sora,sans-serif;font-size:1.15rem;color:#EDEBFF;">{value:.0f}</span>'
            "</div>"
            '<div style="height:6px;border-radius:999px;background:rgba(255,255,255,.07);margin:.55rem 0 .4rem;">'
            f'<div style="height:6px;border-radius:999px;width:{value:.0f}%;'
            'background:linear-gradient(90deg,#8B5CF6,#38BDF8);"></div></div>'
            '<div style="display:flex;justify-content:space-between;font-size:.68rem;color:#7C85AA;">'
            f'<span>{styling.esc(dim["low"])}</span><span>{styling.esc(dim["high"])}</span>'
            "</div></div>"
        )
    styling.grid(cells, columns=4)


def render() -> None:
    user = session.current_user()
    if not user:
        st.stop()
        return
    kb = KnowledgeBase(user["id"])

    styling.page_header(
        "Module 03",
        "AI Personality Analyzer",
        "Eight dimensions, each a weighted blend of your own answers. Every number below can be traced back to "
        "the exact source that produced it - no black box.",
    )

    if not helpers.require_profile(kb, "the personality analysis"):
        return

    analysis = kb.analysis
    scores = kb.scores
    archetype = analysis.get("archetype") or {}

    header_left, header_right = st.columns([1.4, 1], gap="large")
    with header_left:
        with st.container(border=True):
            st.markdown(
                f'<span class="ay-eyebrow">Archetype</span>'
                f'<div style="font-family:Sora,sans-serif;font-size:1.6rem;color:#F4F2FF;margin-top:.5rem;">'
                f'{styling.esc(archetype.get("name", "Unmeasured"))}</div>'
                f'<p class="ay-muted" style="margin-top:.4rem;">{styling.esc(archetype.get("blurb", ""))}</p>'
                f'<p class="ay-muted" style="margin-top:.5rem;">{styling.esc(analysis.get("summary", ""))}</p>',
                unsafe_allow_html=True,
            )
    with header_right:
        with st.container(border=True):
            st.markdown("##### Measurement quality")
            st.progress(min(1.0, kb.completeness), text=f"Completeness {round(kb.completeness * 100)}%")
            st.metric("Analysis confidence", f"{round(float(analysis.get('confidence', 0)) * 100)}%")
            st.caption(
                f"{analysis.get('answered', 0)} of {analysis.get('total_items', 21)} profile signals answered · "
                f"measured {helpers.fmt_datetime((kb.personality or {}).get('measured_at'))}"
            )
            if st.button("Recalculate from saved answers", type="secondary", key="recalc"):
                fresh = pa.analyze(kb.answers)
                db.save_personality(user["id"], fresh)
                helpers.flash("Personality re-analysed from your saved answers.")
                st.rerun()

    st.write("")
    col1, col2 = st.columns(2, gap="large")
    with col1:
        with st.container(border=True):
            st.plotly_chart(styling.radar_figure(scores), key="pers_radar", config={"displayModeBar": False})
    with col2:
        with st.container(border=True):
            st.markdown("##### Dimension ranking")
            ordered = sorted(scores.items(), key=lambda item: item[1], reverse=True)
            fig = styling.horizontal_bar(
                [pa.DIMENSION_LABELS[key] for key, _ in ordered],
                [value for _, value in ordered],
                height=430,
            )
            st.plotly_chart(fig, key="pers_bar", config={"displayModeBar": False})

    st.write("")
    _dimension_cards(scores)

    st.write("")
    left, right = st.columns(2, gap="large")
    with left:
        with st.container(border=True):
            st.markdown("##### Signals working for you")
            st.markdown(
                "\n".join(f"- {item}" for item in analysis.get("strengths", [])) or "- Save more answers"
            )
    with right:
        with st.container(border=True):
            st.markdown("##### Where the same profile can work against you")
            st.markdown(
                "\n".join(f"- {item}" for item in analysis.get("watchouts", [])) or "- Save more answers"
            )

    st.write("")
    with st.expander("How each score was computed (transparent scoring)"):
        explanations = analysis.get("explanations") or []
        if not explanations:
            st.info("No contribution data stored.")
        else:
            dimension = st.selectbox(
                "Dimension",
                [dim["label"] for dim in pa.DIMENSIONS],
                key="pers_dim",
            )
            rows = [item for item in explanations if item["dimension"] == dimension]
            frame = pd.DataFrame(rows)[["source", "value", "weight", "points"]]
            frame.columns = ["Source answer", "Source value (0-100)", "Normalised weight", "Points contributed"]
            st.dataframe(frame, hide_index=True)
            st.caption(
                "Points contributed = source value × normalised weight. The dimension score is the sum of those "
                "points, and missing sources are excluded while the remaining weights are renormalised."
            )
            st.code(
                "dimension_score = Σ(source_value × normalised_weight)\n"
                "normalised_weight = weight / Σ(available weights)",
                language="text",
            )

    st.caption(config.PROFILE_DISCLAIMER)
