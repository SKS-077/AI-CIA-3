"""MODULE 6 :: Decision Simulation Engine."""

from __future__ import annotations

import pandas as pd
import streamlit as st

import config
from agent import learning
from agent import reasoning as reasoning_module
from agent.decision_engine import simulate
from agent.knowledge import SCENARIO_TYPES
from agent.memory import KnowledgeBase
from agent.perception import (
    EXAMPLE_SCENARIOS,
    classify_scenario,
    extract_options,
    suggested_options,
)
from database import db
from utils import helpers, session, styling

TYPE_LABELS: dict[str, str] = {"Auto-detect": "auto"}
for _key, _meta in SCENARIO_TYPES.items():
    TYPE_LABELS[_meta["label"]] = _key

FEEDBACK_MAP = {
    "My AI predicted correctly": "correct",
    "My AI predicted incorrectly": "incorrect",
    "I would choose something else": "different",
}


def _apply_prefill() -> None:
    prefill = st.session_state.pop("ds_prefill", None)
    if prefill:
        st.session_state["ds_scenario"] = prefill.get("text", "")
        st.session_state["ds_options"] = "\n".join(prefill.get("options") or [])
        if prefill.get("type") in SCENARIO_TYPES:
            st.session_state["ds_type"] = SCENARIO_TYPES[prefill["type"]]["label"]


def _score_frame(result: dict) -> pd.DataFrame:
    frame = pd.DataFrame(reasoning_module.facet_breakdown(result))
    return frame


def _render_feedback(entry: dict, kb: KnowledgeBase) -> None:
    result = entry["result"]
    decision_id = entry["id"]
    labels = [option["label"] for option in result["options"]]

    with st.container(border=True):
        st.markdown("##### Was your twin right?")
        st.caption(
            "Feedback updates the criterion weights with an exponential rule and is stored in `user_feedback`, "
            "so the twin's next prediction uses what you just taught it."
        )
        verdict = st.radio(
            "Your verdict",
            list(FEEDBACK_MAP),
            index=None,
            horizontal=True,
            key=f"fb_{decision_id}",
        )
        actual = None
        if verdict == "I would choose something else":
            actual = st.selectbox("What would you actually choose?", labels, key=f"fb_actual_{decision_id}")
        note = st.text_input("Optional note (why)", key=f"fb_note_{decision_id}")
        if st.button("Submit feedback & update weights", key=f"fb_submit_{decision_id}"):
            if not verdict:
                st.warning("Pick a verdict first.")
            else:
                try:
                    outcome = learning.apply_feedback(
                        kb.user_id,
                        {"id": decision_id, "result": result},
                        FEEDBACK_MAP[verdict],
                        actual_choice=actual,
                        note=note or None,
                    )
                except ValueError as exc:
                    st.error(str(exc))
                else:
                    st.success(outcome["message"])
                    changes = pd.DataFrame(
                        [
                            {
                                "Criterion": config.CRITERION_LABELS.get(key, key),
                                "Weight before": f"{round(result['weights'].get(key, 0) * 100, 1)}%",
                                "Weight after": f"{round(outcome['weights'].get(key, 0) * 100, 1)}%",
                            }
                            for key in config.DEFAULT_CRITERION_WEIGHTS
                        ]
                    )
                    st.dataframe(changes, hide_index=True)
                    if outcome["facets"]:
                        st.caption(
                            "Facet signals updated: "
                            + ", ".join(f"{key} → {value:.2f}" for key, value in outcome["facets"].items())
                        )


def _render_result(entry: dict, kb: KnowledgeBase) -> None:
    result = entry["result"]
    winner = result["options"][0]
    runner = result["options"][1]
    labels = [option["label"] for option in result["options"]]

    with st.container(border=True):
        st.markdown(
            f'<span class="ay-eyebrow">Predicted choice</span>'
            f'<div style="font-family:Sora,sans-serif;font-size:1.9rem;color:#F4F2FF;margin:.4rem 0 .2rem 0;">'
            f"{styling.esc(result['winner'])}</div>"
            f'<div class="ay-muted">Score <b>{winner["total"]}/100</b> · '
            f"{abs(result['margin']):.1f} points ahead of '{styling.esc(result['runner_up'])}' "
            f"({runner['total']}/100) · confidence <b>{result['confidence_pct']}%</b></div>",
            unsafe_allow_html=True,
        )

    col1, col2 = st.columns([1.1, 1], gap="large")
    with col1:
        with st.container(border=True):
            st.markdown("##### Option comparison")
            fig = styling.horizontal_bar(labels, [option["total"] for option in result["options"]])
            st.plotly_chart(fig, key=f"ds_bar_{entry['id']}", config={"displayModeBar": False})
    with col2:
        with st.container(border=True):
            st.markdown("##### Criterion matrix")
            st.dataframe(_score_frame(result), hide_index=True)
            st.caption(
                "A criterion with no usable signal is scored neutral (50) and flagged in the evidence, so a "
                "vaguely worded option cannot win by skipping criteria."
            )

    st.markdown(reasoning_module.decision_narrative(result, kb))

    with st.expander("Agent reasoning trace"):
        for step in result["reasoning_steps"]:
            st.markdown(f"**{step['stage']} · {step['title']}**  \n{step['detail']}")

    with st.expander("Per-option evidence"):
        for option in result["options"]:
            st.markdown(f"**{option['label']}** — {option['total']}/100")
            for criterion, score in option["scores"].items():
                if score is None:
                    continue
                st.markdown(
                    f"- {config.CRITERION_LABELS.get(criterion, criterion)}: {round(score)}/100 — "
                    f"{option['notes'].get(criterion, '')}"
                )

    _render_feedback(entry, kb)


def render() -> None:
    user = session.current_user()
    if not user:
        st.stop()
        return
    _apply_prefill()
    kb = KnowledgeBase(user["id"])

    styling.page_header(
        "Module 06",
        "Decision Simulation Engine",
        "Describe a real scenario, list the options, and the twin scores each one against your profile with a "
        "weighted multi-criteria model. Every contribution is shown.",
    )

    if not helpers.require_profile(kb, "decision simulation"):
        return

    form_column, side_column = st.columns([1.15, 0.85], gap="large")

    with form_column:
        with st.container(border=True):
            st.markdown("##### Scenario")
            with st.form("simulation_form"):
                scenario_type_label = st.selectbox(
                    "Scenario type", list(TYPE_LABELS), key="ds_type"
                )
                scenario_text = st.text_area(
                    "Describe the situation",
                    key="ds_scenario",
                    height=120,
                    placeholder=(
                        "e.g. My friends invited me to a party tonight, but my exam is in three days "
                        "and I still have two chapters to revise."
                    ),
                )
                options_text = st.text_area(
                    "Options (one per line)",
                    key="ds_options",
                    height=110,
                    placeholder="Attend the party\nStay home and revise\nGo for an hour, then study",
                )
                urgency = st.slider("Urgency", 0, 100, 60, key="ds_urgency")
                run = st.form_submit_button("Run decision simulation")

            if run:
                labels = [line.strip() for line in (options_text or "").splitlines() if line.strip()]
                if not labels and scenario_text.strip():
                    labels = extract_options(scenario_text)
                type_key = TYPE_LABELS[scenario_type_label]

                if len(labels) < 2:
                    st.error(
                        "A simulation needs at least two distinct options. Add them above, or use the suggested "
                        "options below."
                    )
                    base_type = classify_scenario(scenario_text) if type_key == "auto" else type_key
                    st.session_state["ds_suggested"] = suggested_options(base_type)
                elif not scenario_text.strip():
                    st.error("Describe the situation so the twin knows what it is deciding about.")
                else:
                    try:
                        result = simulate(
                            kb,
                            scenario_text.strip(),
                            labels,
                            scenario_type=None if type_key == "auto" else type_key,
                            urgency=urgency / 100,
                        )
                    except ValueError as exc:
                        st.error(str(exc))
                    else:
                        payload = [{"label": item["label"], "facets": item["facets"]} for item in result["options"]]
                        decision_id = db.save_decision(
                            kb.user_id,
                            scenario_text.strip(),
                            result["scenario_type"],
                            result["urgency"],
                            payload,
                            result,
                        )
                        st.session_state["ds_result"] = {
                            "id": decision_id,
                            "result": result,
                            "scenario": scenario_text.strip(),
                        }
                        st.session_state["ds_suggested"] = None

            suggested = st.session_state.get("ds_suggested")
            if suggested:
                st.info("Suggested options for this scenario type: **" + " · ".join(suggested) + "**")
                if st.button("Use these options", key="ds_use_suggested"):
                    st.session_state["ds_prefill"] = {
                        "text": st.session_state.get("ds_scenario", ""),
                        "options": suggested,
                    }
                    st.session_state["ds_suggested"] = None
                    st.rerun()

    with side_column:
        with st.container(border=True):
            st.markdown("##### Example scenarios")
            st.caption("Labelled examples for demonstration - load one, then edit it freely.")
            for index, example in enumerate(EXAMPLE_SCENARIOS):
                if st.button(example["title"], key=f"example_{index}", width="stretch"):
                    st.session_state["ds_prefill"] = {
                        "text": example["text"],
                        "options": example["options"],
                        "type": example["type"],
                    }
                    st.rerun()

        with st.container(border=True):
            st.markdown("##### Current model")
            weights = kb.criterion_weights()
            for key, value in sorted(weights.items(), key=lambda item: item[1], reverse=True):
                st.markdown(
                    f'<div style="display:flex;justify-content:space-between;font-size:.8rem;'
                    'padding:.2rem 0;">'
                    f'<span style="color:#B7BEDB;">{styling.esc(config.CRITERION_LABELS[key])}</span>'
                    f'<span style="color:#E9E6FF;">{round(value * 100)}%</span></div>',
                    unsafe_allow_html=True,
                )
            st.caption(
                f"{kb.feedback['total']} feedback round(s) applied. Weights are editable in Settings."
            )

    entry = st.session_state.get("ds_result")
    if entry:
        st.write("")
        st.caption(
            f"Saved as decision #{entry['id']} · {helpers.fmt_datetime('')[:0] if False else ''}"
            f"urgency {round(entry['result']['urgency'] * 100)}% · type {entry['result']['scenario_type']}"
        )
        _render_result(entry, kb)

    st.write("")
    with st.container(border=True):
        st.markdown("##### Decision history")
        decisions = db.get_decisions(user["id"], limit=15)
        if not decisions:
            st.caption("No simulations saved yet.")
        for row in decisions:
            badge = row["feedback"] or "no feedback"
            title = (
                f"{row['scenario_text'][:70]} → {row['chosen_label']} "
                f"({round(float(row['confidence']) * 100)}%) · {badge}"
            )
            with st.expander(title):
                st.caption(
                    f"{helpers.fmt_datetime(row['created_at'])} · type {row['scenario_type']} · "
                    f"urgency {round(float(row['urgency']) * 100)}%"
                )
                options = row["result"].get("options", [])
                if options:
                    frame = pd.DataFrame(
                        [
                            {
                                "Option": option["label"],
                                "Score": option["total"],
                                **{
                                    config.CRITERION_LABELS.get(key, key): (
                                        round(value) if value is not None else None
                                    )
                                    for key, value in option["scores"].items()
                                },
                            }
                            for option in options
                        ]
                    )
                    st.dataframe(frame, hide_index=True)
                st.markdown(f"_{row['result'].get('summary', '')}_")

                if not row["feedback"]:
                    verdict = st.radio(
                        "Feedback",
                        list(FEEDBACK_MAP),
                        index=None,
                        horizontal=True,
                        key=f"hist_fb_{row['id']}",
                    )
                    actual = None
                    if verdict == "I would choose something else":
                        actual = st.selectbox(
                            "Actual choice",
                            [option["label"] for option in options],
                            key=f"hist_actual_{row['id']}",
                        )
                    if st.button("Apply feedback", key=f"hist_submit_{row['id']}"):
                        if not verdict:
                            st.warning("Pick a verdict first.")
                        else:
                            try:
                                outcome = learning.apply_feedback(
                                    user["id"],
                                    {"id": row["id"], "result": row["result"]},
                                    FEEDBACK_MAP[verdict],
                                    actual_choice=actual,
                                )
                            except ValueError as exc:
                                st.error(str(exc))
                            else:
                                helpers.flash(outcome["message"])
                                st.rerun()

    st.caption(config.SIMULATION_DISCLAIMER)
