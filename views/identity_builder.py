"""MODULE 2 :: AI Identity Builder."""

from __future__ import annotations

import streamlit as st

import config
from agent import personality_analyzer as pa
from agent.memory import KnowledgeBase
from database import db
from utils import helpers, session, styling

OPTIONS = pa.OPTIONS


def _index(options: list[str], value, default: int = 0) -> int:
    try:
        return options.index(value)
    except (ValueError, AttributeError):
        return default


def _validate(answers: dict) -> list[str]:
    errors: list[str] = []
    if len((answers.get("display_name") or "").strip()) < 2:
        errors.append("A display name with at least 2 characters is required.")
    if len(answers.get("personality_tags") or []) < 2:
        errors.append("Select at least two personality tags.")
    if len(answers.get("hobbies") or []) < 1:
        errors.append("Select at least one hobby or interest.")
    if not answers.get("priorities"):
        errors.append("Choose at least one priority.")
    if not answers.get("goals"):
        errors.append("Write at least one personal goal (one per line).")
    return errors


def render() -> None:
    user = session.current_user()
    if not user:
        st.stop()
        return

    kb = KnowledgeBase(user["id"])
    answers = kb.answers
    editing = kb.has_profile

    styling.page_header(
        "Module 02",
        "AI Identity Builder" if not editing else "Edit your AI identity",
        "Everything the twin knows about you starts here. Answers are stored as structured data in SQLite, "
        "scored by a transparent rule set, and used by every other module.",
    )
    if editing:
        st.info(
            "You already have a saved profile. Saving again replaces the answers and re-runs the analysis - "
            "your existing goals keep their progress."
        )

    with st.form("identity_form"):
        st.markdown("#### 01 · Identity")
        col_a, col_b = st.columns(2)
        with col_a:
            display_name = st.text_input(
                "Display name *", value=answers.get("display_name", ""), key="ib_name",
                placeholder="What should your twin call you?",
            )
        with col_b:
            age_range = st.selectbox(
                "Age range (optional)", OPTIONS["age_range"],
                index=_index(OPTIONS["age_range"], answers.get("age_range")), key="ib_age",
            )
        tags = st.multiselect(
            "How would people describe you? *",
            OPTIONS["personality_tags"],
            default=[tag for tag in (answers.get("personality_tags") or []) if tag in OPTIONS["personality_tags"]],
            key="ib_tags",
            help="Pick the words that feel true most of the time, not the ones you wish were true.",
        )

        styling.divider()
        st.markdown("#### 02 · Personality dials")
        st.caption("Move each dial to where you honestly sit. There are no right answers.")
        col1, col2 = st.columns(2)
        with col1:
            social_energy = st.slider(
                "Social energy", 0, 100, int(answers.get("social_energy", 50)), key="ib_social",
                help="0 = you recharge alone · 100 = you recharge around people",
            )
            planning = st.slider(
                "Planning", 0, 100, int(answers.get("planning", 50)), key="ib_planning",
                help="0 = spontaneous · 100 = structured",
            )
            decision_speed = st.slider(
                "Decision speed", 0, 100, int(answers.get("decision_speed", 50)), key="ib_speed",
                help="0 = deliberate · 100 = quick",
            )
        with col2:
            analytical_intuitive = st.slider(
                "Analytical vs intuitive", 0, 100, int(answers.get("analytical_intuitive", 50)),
                key="ib_intuition", help="0 = analytical · 100 = intuitive",
            )
            risk_tolerance = st.slider(
                "Risk tolerance", 0, 100, int(answers.get("risk_tolerance", 50)), key="ib_risk",
                help="0 = cautious · 100 = bold",
            )
            ambition = st.slider(
                "Ambition", 0, 100, int(answers.get("ambition", 50)), key="ib_ambition",
                help="0 = content with now · 100 = driven toward more",
            )

        styling.divider()
        st.markdown("#### 03 · Preferences and habits")
        col1, col2 = st.columns(2)
        with col1:
            group_preference = st.selectbox(
                "Preferred group size", OPTIONS["group_preference"],
                index=_index(OPTIONS["group_preference"], answers.get("group_preference")), key="ib_group",
            )
            communication_style = st.selectbox(
                "How should your twin talk to you?", OPTIONS["communication_style"],
                index=_index(OPTIONS["communication_style"], answers.get("communication_style")), key="ib_comm",
            )
            work_environment = st.selectbox(
                "Where do you do your best work?", OPTIONS["work_environment"],
                index=_index(OPTIONS["work_environment"], answers.get("work_environment")), key="ib_env",
            )
        with col2:
            motivation = st.selectbox(
                "What drives you most?", OPTIONS["motivation"],
                index=_index(OPTIONS["motivation"], answers.get("motivation")), key="ib_motivation",
            )
            study_habit = st.selectbox(
                "Your work and study rhythm", OPTIONS["study_habit"],
                index=_index(OPTIONS["study_habit"], answers.get("study_habit")), key="ib_study",
            )
            decision_style = st.selectbox(
                "When a decision is hard, you usually...", OPTIONS["decision_style"],
                index=_index(OPTIONS["decision_style"], answers.get("decision_style")), key="ib_decision",
            )

        hobbies = st.multiselect(
            "Hobbies and interests", OPTIONS["hobbies"],
            default=[hobby for hobby in (answers.get("hobbies") or []) if hobby in OPTIONS["hobbies"]],
            key="ib_hobbies",
        )
        favourite_activities = st.text_area(
            "Favourite activities in your own words",
            value=answers.get("favourite_activities", ""),
            key="ib_activities",
            placeholder="e.g. building side projects, long walks, debating with friends",
            height=80,
        )

        styling.divider()
        st.markdown("#### 04 · Goals and priorities")
        priorities = st.multiselect(
            "Ranked priorities * (order matters - the first is your top priority)",
            OPTIONS["priorities"],
            default=[p for p in (answers.get("priorities") or []) if p in OPTIONS["priorities"]],
            key="ib_priorities",
            help="Selection order is kept: the first item carries the most weight in decisions.",
        )
        goals_text = st.text_area(
            "Personal goals * (one per line)",
            value="\n".join(answers.get("goals") or []),
            key="ib_goals",
            placeholder="Land a summer internship\nBuild a personal project\nRun 5 km without stopping",
            height=110,
        )

        styling.divider()
        st.markdown("#### 05 · Reflection")
        col1, col2 = st.columns(2)
        with col1:
            strengths = st.text_area(
                "Strengths you actually use", value=answers.get("strengths", ""),
                key="ib_strengths", height=90,
                placeholder="What do people rely on you for?",
            )
        with col2:
            improvement_areas = st.text_area(
                "Areas you want to improve", value=answers.get("improvement_areas", ""),
                key="ib_improve", height=90,
                placeholder="Where does your own behaviour get in the way?",
            )

        submitted = st.form_submit_button("Save profile & generate my twin")

    if submitted:
        goals_list = [line.strip() for line in goals_text.splitlines() if line.strip()]
        payload = {
            "display_name": display_name.strip(),
            "age_range": age_range,
            "personality_tags": tags,
            "social_energy": social_energy,
            "group_preference": group_preference,
            "analytical_intuitive": analytical_intuitive,
            "planning": planning,
            "risk_tolerance": risk_tolerance,
            "decision_speed": decision_speed,
            "ambition": ambition,
            "motivation": motivation,
            "hobbies": hobbies,
            "favourite_activities": favourite_activities.strip(),
            "communication_style": communication_style,
            "work_environment": work_environment,
            "study_habit": study_habit,
            "decision_style": decision_style,
            "priorities": priorities,
            "goals": goals_list,
            "strengths": strengths.strip(),
            "improvement_areas": improvement_areas.strip(),
        }

        errors = _validate(payload)
        if errors:
            for error in errors:
                st.error(error)
        else:
            db.save_profile(user["id"], payload)
            analysis = pa.analyze(payload)
            db.save_personality(user["id"], analysis)
            if not db.get_preferences(user["id"], "criterion_weight"):
                db.set_preferences(user["id"], "criterion_weight", config.DEFAULT_CRITERION_WEIGHTS)
            added = db.sync_profile_goals(user["id"], goals_list)
            helpers.flash(
                f"Profile saved. Twin rebuilt with {len(analysis['scores'])} dimensions, "
                f"archetype '{analysis['archetype']['name']}' and {added} new goal(s)."
            )
            st.rerun()

    if editing:
        styling.divider()
        st.markdown("#### Current analysis")
        col1, col2, col3 = st.columns(3)
        col1.metric("Archetype", kb.archetype)
        col2.metric("Profile completeness", f"{round(kb.completeness * 100)}%")
        col3.metric("Last saved", helpers.fmt_datetime((kb.profile_row or {}).get("updated_at")))
        if kb.has_scores:
            styling.badge_row(
                [
                    (f"{dim['label']} {round(kb.scores[dim['key']])}", "")
                    for dim in pa.DIMENSIONS
                    if dim["key"] in kb.scores
                ]
            )
    st.caption(config.PROFILE_DISCLAIMER)
