"""MODULE 5 :: AI Twin Chat."""

from __future__ import annotations

import streamlit as st

import config
from agent import twin
from agent.memory import KnowledgeBase
from database import db
from utils import helpers, session, styling, voice

USER_AVATAR = str(config.TWIN_AVATAR_PATH) if config.TWIN_AVATAR_PATH.exists() else "🧑"


def _render_reasoning(meta: dict) -> None:
    steps = meta.get("reasoning") or []
    grounding = meta.get("grounding") or []
    if not steps and not grounding:
        return
    with st.expander("Why this answer · reasoning trace"):
        for step in steps:
            st.markdown(f"**{step.get('stage')} · {step.get('title')}**  \n{step.get('detail')}")
        if grounding:
            st.markdown("**Profile facts used**")
            st.markdown("\n".join(f"- {fact}" for fact in grounding))
        if meta.get("decision_id"):
            st.caption(f"Simulation saved as decision #{meta['decision_id']} - give feedback in Decision Simulator.")


def _handle(prompt: str, kb: KnowledgeBase, history: list[dict]) -> None:
    db.add_chat_message(kb.user_id, "user", prompt)
    with st.chat_message("user", avatar=USER_AVATAR):
        st.markdown(prompt)
    with st.chat_message("assistant", avatar="🤖"):
        with st.spinner("Retrieving your profile and reasoning..."):
            response = twin.generate_reply(kb, prompt, history=history[-6:])
        st.markdown(response.text)
        _render_reasoning(response.to_meta())
    db.add_chat_message(
        kb.user_id, "assistant", response.text, response.intent, response.to_meta()
    )
    st.rerun()


def render() -> None:
    user = session.current_user()
    if not user:
        st.stop()
        return
    kb = KnowledgeBase(user["id"])

    styling.page_header(
        "Module 05",
        "Twin Chat",
        "Ask your twin what you would choose, what drives you, or how you would handle something. "
        "Every reply is built from your saved profile and can show its reasoning.",
    )

    if not helpers.require_profile(kb, "the twin chat"):
        return

    messages = db.get_chat_messages(user["id"], limit=80)

    header_left, header_right = st.columns([1.4, 1])
    with header_left:
        st.caption(
            f"{len(messages)} message(s) stored · style: **{kb.communication_style}** · "
            f"profile {round(kb.completeness * 100)}% complete"
        )
    with header_right:
        st.caption(
            "Gemini narrative layer: " + ("enabled" if config.GEMINI_ENABLED else "not configured")
        )

    transcript = voice.voice_input_block("Twin Chat")
    if transcript and st.session_state.get("_last_voice_transcript") != transcript:
        st.session_state["_last_voice_transcript"] = transcript
        st.session_state["pending_prompt"] = transcript
        st.rerun()

    if not messages:
        with st.container(border=True):
            st.markdown("##### Start with one of these")
            starter_columns = st.columns(2)
            for index, prompt in enumerate(twin.starter_prompts(kb)):
                with starter_columns[index % 2]:
                    if st.button(prompt, key=f"starter_{index}", width="stretch"):
                        st.session_state["pending_prompt"] = prompt
                        st.rerun()

    for message in messages:
        role = message["role"]
        if role == "user":
            with st.chat_message("user", avatar=USER_AVATAR):
                st.markdown(message["content"])
        else:
            with st.chat_message("assistant", avatar="🤖"):
                st.markdown(message["content"])
                _render_reasoning(message.get("meta") or {})

    last_reply = next((m for m in reversed(messages) if m["role"] == "assistant"), None)
    if last_reply:
        voice.speak_button(last_reply["content"], label="🔊 Listen to the last reply")

    pending = st.session_state.pop("pending_prompt", None)
    if pending:
        _handle(pending, kb, messages)

    prompt = st.chat_input("Ask your twin anything about how you decide, what you value, or what to do next...")
    if prompt:
        _handle(prompt, kb, messages)
