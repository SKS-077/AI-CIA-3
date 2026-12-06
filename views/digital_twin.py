"""MODULE 4 :: AI Digital Twin Generator (identity page)."""

from __future__ import annotations

import streamlit as st

import config
from agent import personality_analyzer as pa
from agent import twin
from agent.memory import KnowledgeBase
from database import db
from utils import helpers, session, styling, voice


def render() -> None:
    user = session.current_user()
    if not user:
        st.stop()
        return
    uid = user["id"]
    kb = KnowledgeBase(uid)

    styling.page_header(
        "Module 04",
        "Your AI Digital Twin",
        "The persona the agent speaks from. It is generated from your stored profile, follows your chosen "
        "communication style, and has no memories beyond what you saved.",
    )

    if not helpers.require_profile(kb, "the twin profile"):
        return

    left, right = st.columns([1, 1.25], gap="large")

    with left:
        with st.container(border=True):
            styling.avatar(helpers.initials(kb.display_name), size=104)
            st.markdown(
                f'<div style="margin-top:.8rem;font-family:Sora,sans-serif;font-size:1.4rem;color:#F4F2FF;">'
                f"{styling.esc(kb.display_name)}</div>"
                f'<div class="ay-small" style="margin-bottom:.6rem;">Digital twin · {styling.esc(kb.archetype)}</div>'
                + styling.chips(
                    [
                        kb.communication_style,
                        kb.answers.get("motivation") or "motivation unset",
                        kb.answers.get("decision_style") or "decision style unset",
                    ]
                ),
                unsafe_allow_html=True,
            )
            st.markdown(
                f'<p class="ay-muted" style="margin-top:.8rem;">{styling.esc((kb.analysis or {}).get("summary", ""))}</p>',
                unsafe_allow_html=True,
            )

        with st.container(border=True):
            st.markdown("##### Identity card")
            facts = [
                ("Preferred environment", kb.answers.get("work_environment")),
                ("Group preference", kb.answers.get("group_preference")),
                ("Study / work rhythm", kb.answers.get("study_habit")),
                ("Core motivation", kb.answers.get("motivation")),
                ("Decision style", kb.answers.get("decision_style")),
                ("Age range", kb.answers.get("age_range")),
            ]
            for label, value in facts:
                if value and value != "Prefer not to say":
                    st.markdown(
                        f'<div style="display:flex;justify-content:space-between;padding:.28rem 0;'
                        'border-bottom:1px solid rgba(124,88,255,.10);">'
                        f'<span class="ay-small">{styling.esc(label)}</span>'
                        f'<span style="font-size:.82rem;color:#E3E7FF;">{styling.esc(value)}</span></div>',
                        unsafe_allow_html=True,
                    )

    with right:
        with st.container(border=True):
            st.markdown("##### Voice sample")
            st.markdown(
                f'<div style="padding:.85rem 1rem;border-radius:14px;background:rgba(10,13,28,.6);'
                'border:1px solid rgba(124,88,255,.18);">'
                f'<p style="margin:0;color:#DCE1FA;font-size:.9rem;">{styling.esc(twin.greeting(kb))}</p></div>',
                unsafe_allow_html=True,
            )
            voice.speak_button(twin.greeting(kb), label="🔊 Hear this in the twin's voice")

        with st.container(border=True):
            st.markdown("##### Personality dimensions")
            styling.badge_row(
                [
                    (f"{dim['label']} {round(kb.scores.get(dim['key'], 0))}", "")
                    for dim in pa.DIMENSIONS
                ]
            )
            weakest = sorted(kb.scores.items(), key=lambda item: item[1])[:2]
            strongest = sorted(kb.scores.items(), key=lambda item: item[1], reverse=True)[:2]
            st.markdown(
                f'<p class="ay-muted" style="margin-top:.7rem;">Strongest signals: '
                f'<b>{styling.esc(", ".join(f"{pa.DIMENSION_LABELS[k]} {round(v)}" for k, v in strongest))}</b>. '
                f'Lean points: '
                f'{styling.esc(", ".join(f"{pa.DIMENSION_LABELS[k]} {round(v)}" for k, v in weakest))}. '
                "The twin treats these as affinities, not rules.</p>",
                unsafe_allow_html=True,
            )

        with st.container(border=True):
            st.markdown("##### What the twin actually knows")
            st.progress(min(1.0, kb.completeness), text=f"Profile completeness {round(kb.completeness * 100)}%")
            col_a, col_b, col_c = st.columns(3)
            col_a.metric("Dimensions", len(kb.scores))
            col_b.metric("Goals", len(kb.goals))
            col_c.metric("Learning rounds", kb.feedback["total"])
            st.caption(
                "The twin answers only from these stored facts. If something is missing it says so instead of "
                "inventing a memory."
            )

    st.write("")
    with st.container(border=True):
        st.markdown("##### Quick ask")
        st.caption("A one-off question answered by the twin, saved into your chat history.")
        question = st.text_input(
            "Ask your twin",
            key="dt_question",
            placeholder="What would I probably choose between a safe job and a startup?",
            label_visibility="collapsed",
        )
        if st.button("Ask the twin", key="dt_ask") and question.strip():
            with st.spinner("Reasoning over your profile..."):
                response = twin.generate_reply(kb, question.strip())
            db.add_chat_message(uid, "user", question.strip())
            db.add_chat_message(uid, "assistant", response.text, response.intent, response.to_meta())
            st.session_state["dt_answer"] = {
                "question": question.strip(),
                "text": response.text,
                "meta": response.to_meta(),
            }

        answer = st.session_state.get("dt_answer")
        if answer:
            st.markdown(
                f'<p class="ay-small" style="margin-top:.8rem;">You asked: {styling.esc(answer["question"])}</p>',
                unsafe_allow_html=True,
            )
            st.markdown(answer["text"])
            with st.expander("Why this answer · reasoning trace"):
                for step in answer["meta"].get("reasoning", []):
                    st.markdown(f"**{step.get('stage')} · {step.get('title')}**  \n{step.get('detail')}")
                grounding = answer["meta"].get("grounding") or []
                if grounding:
                    st.markdown("**Profile facts used**")
                    st.markdown("\n".join(f"- {fact}" for fact in grounding))
            st.caption("Full conversation and history live in **Twin Chat**.")

    st.caption(config.SIMULATION_DISCLAIMER)
