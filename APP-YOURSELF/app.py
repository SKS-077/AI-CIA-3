"""APP YOURSELF - What If You Were an AI?

Entry point: database bootstrap, authentication gate, sidebar shell and the
multi-page navigation. Every page module exposes ``render()``.
"""

from __future__ import annotations

import streamlit as st

import config
from database import db

st.set_page_config(
    page_title=f"{config.APP_NAME} - {config.APP_SUBTITLE}",
    page_icon="🧠",
    layout="wide",
    initial_sidebar_state="expanded",
)

db.init_db()

from agent.memory import KnowledgeBase  # noqa: E402
from views import (  # noqa: E402
    analytics,
    daily_plan,
    dashboard,
    decision_simulator,
    digital_twin,
    goal_advisor,
    identity_builder,
    personality,
    settings,
    twin_chat,
)
from utils import authentication, helpers, session, styling  # noqa: E402

styling.inject_css()


# ---------------------------------------------------------------------------
# Landing page + authentication gate
# ---------------------------------------------------------------------------
FEATURES = [
    ("AI Identity Builder", "21 signals across personality, habits, risk and goals - saved in SQLite and editable any time."),
    ("Personality Analyzer", "Eight transparent dimensions, each with the exact contribution of every source answer."),
    ("Decision Simulator", "A weighted multi-criteria model scores every option and explains the gap between them."),
    ("Adaptive Memory", "Your feedback adjusts the criterion weights, and the change is stored and shown to you."),
]

AGENT_CYCLE = [
    "Perception", "Knowledge base", "Retrieval", "Reasoning",
    "Decision", "Action", "Feedback", "Learning",
]


def _auth_screen() -> None:
    left, right = st.columns([1.18, 0.82], gap="large")

    with left:
        styling.brand_block("AI DIGITAL TWIN")
        st.write("")
        styling.hero(
            'APP <span class="ay-grad">YOURSELF</span>'
            '<div style="font-size:.42em;color:#A9B0D0;font-weight:400;margin-top:.35rem;'
            'letter-spacing:0;">What if you were an AI?</div>',
            config.APP_TAGLINE
            + " Build a digital representation of yourself, then watch it reason about your choices - "
            "with every score traceable back to what you saved.",
            eyebrow="CIA-3 · Artificial Intelligence project",
        )
        st.write("")
        styling.badge_row(
            [
                ("Rule-based reasoning", ""),
                ("SQLite memory", "cyan"),
                ("Optional Gemini layer", "green"),
                ("No paid API required", "amber"),
            ]
        )
        st.write("")
        styling.grid([styling.info_card(title, body) for title, body in FEATURES], columns=2)
        st.write("")
        styling.note(
            "The twin is a simulation. It estimates what you might choose from the profile you wrote - "
            "it is not a psychological test and cannot predict human behaviour."
        )

    with right:
        with st.container(border=True):
            st.markdown(
                '<h3 style="font-family:Sora,sans-serif;font-size:1.05rem;margin:0 0 .2rem 0;'
                'color:#F2F0FF;">Enter the twin</h3>'
                '<p class="ay-small" style="margin-bottom:.8rem;">Your profile, chat and decisions stay in a '
                "local SQLite file.</p>",
                unsafe_allow_html=True,
            )
            login_tab, register_tab = st.tabs(["Sign in", "Create account"])

            with login_tab:
                with st.form("login_form"):
                    identifier = st.text_input("Username or email", key="login_identifier", placeholder="demo_twin")
                    password = st.text_input("Password", type="password", key="login_password")
                    submitted = st.form_submit_button("Sign in")
                if submitted:
                    errors = authentication.validate_login(identifier, password)
                    if errors:
                        for error in errors:
                            st.error(error)
                    else:
                        user = authentication.authenticate(identifier, password)
                        if user:
                            session.login(user)
                            st.rerun()
                        else:
                            st.error("Those credentials do not match an account.")

            with register_tab:
                with st.form("register_form"):
                    new_username = st.text_input("Username", key="reg_username", placeholder="your_name")
                    new_email = st.text_input("Email", key="reg_email", placeholder="you@example.com")
                    new_password = st.text_input("Password", type="password", key="reg_password")
                    confirm = st.text_input("Confirm password", type="password", key="reg_confirm")
                    agreed = st.checkbox(
                        "I understand the twin's answers are simulations, not facts about me.",
                        key="reg_agree",
                    )
                    created = st.form_submit_button("Create my twin")
                if created:
                    errors = authentication.validate_registration(
                        new_username, new_email, new_password, confirm
                    )
                    if not agreed:
                        errors.append("Please acknowledge the simulation notice.")
                    if errors:
                        for error in errors:
                            st.error(error)
                    else:
                        ok, message = authentication.register_user(new_username, new_email, new_password)
                        if ok:
                            user = db.get_user(int(message))
                            if user:
                                session.login(user)
                                helpers.flash(
                                    "Account created. Next step: build your AI identity profile."
                                )
                                st.rerun()
                        else:
                            st.error(message)

            st.markdown('<div class="ay-divider"></div>', unsafe_allow_html=True)
            if st.button("Explore the demo twin (sample data)", type="secondary", key="demo_login"):
                try:
                    user = helpers.ensure_demo_user()
                except Exception as exc:  # pragma: no cover - defensive
                    st.error(f"Could not create the demo account: {exc}")
                else:
                    session.login(user)
                    helpers.flash(
                        "Signed in to the demo account. Every value in it is clearly labelled sample data."
                    )
                    st.rerun()
            st.caption("Demo credentials: demo_twin / DemoTwin#2026")

    st.write("")
    with st.container(border=True):
        st.markdown(
            '<p class="ay-small" style="letter-spacing:.16em;text-transform:uppercase;'
            'color:#8E97BD;margin-bottom:.4rem;">The agent cycle</p>',
            unsafe_allow_html=True,
        )
        st.markdown(
            " → ".join(f'<span class="ay-chip">{step}</span>' for step in AGENT_CYCLE),
            unsafe_allow_html=True,
        )
        st.markdown(
            '<p class="ay-small" style="margin-top:.6rem;">Each stage is a separate Python module: '
            "<code>perception.py</code>, <code>memory.py</code>, <code>reasoning.py</code>, "
            "<code>decision_engine.py</code>, <code>learning.py</code>.</p>",
            unsafe_allow_html=True,
        )


# ---------------------------------------------------------------------------
# Pages
# ---------------------------------------------------------------------------
PAGES = {
    "Workspace": [
        st.Page(dashboard.render, title="Dashboard", icon="🏠", url_path="dashboard", default=True),
        st.Page(daily_plan.render, title="Daily Plan", icon="🗓️", url_path="daily-plan"),
        st.Page(identity_builder.render, title="AI Identity Builder", icon="🧬", url_path="identity"),
        st.Page(personality.render, title="Personality Analysis", icon="📊", url_path="personality"),
        st.Page(digital_twin.render, title="AI Twin Profile", icon="🤖", url_path="twin"),
    ],
    "Interaction": [
        st.Page(twin_chat.render, title="Twin Chat", icon="💬", url_path="chat"),
        st.Page(decision_simulator.render, title="Decision Simulator", icon="⚖️", url_path="decisions"),
        st.Page(goal_advisor.render, title="Goal Advisor", icon="🎯", url_path="goals"),
    ],
    "Insight": [
        st.Page(analytics.render, title="Analytics", icon="📈", url_path="analytics"),
        st.Page(settings.render, title="Settings & Privacy", icon="⚙️", url_path="settings"),
    ],
}


def _sidebar_header(user: dict) -> None:
    kb = KnowledgeBase(user["id"])
    with st.sidebar:
        styling.brand_block()
        status = "Profile ready" if kb.has_scores else "Profile not built"
        html = (
            '<div class="ay-card" style="padding:.7rem .8rem;margin-top:.65rem;">'
            '<div style="display:flex;align-items:center;gap:.6rem;">'
            f'<div class="ay-avatar" style="width:36px;height:36px;font-size:.78rem;">'
            f"{styling.avatar_image_html(36, kb.display_name) or styling.esc(helpers.initials(kb.display_name))}</div>"
            "<div>"
            f'<div style="font-weight:600;font-size:.86rem;color:#EDEBFF;">{styling.esc(kb.display_name)}</div>'
            f'<div class="ay-small">{styling.esc(kb.archetype)}</div>'
            "</div></div>"
            f'<div class="ay-small" style="margin-top:.5rem;">{styling.esc(status)} · '
            f"{round(kb.completeness * 100)}% complete</div>"
            "</div>"
        )
        st.markdown(html, unsafe_allow_html=True)
        if helpers.is_demo_user(user):
            st.caption("Demo account · sample data")


def main() -> None:
    user = session.current_user()
    if not user:
        _auth_screen()
        st.stop()
        return

    _sidebar_header(user)
    navigation = st.navigation(PAGES, position="sidebar")
    with st.sidebar:
        st.markdown('<div style="height:.35rem"></div>', unsafe_allow_html=True)
        if st.button("Sign out", type="secondary", key="sign_out"):
            session.logout()
            st.rerun()
        st.markdown(
            f'<p class="ay-small" style="text-align:center;margin-top:.5rem;">v{config.VERSION} · '
            "rule-based agent</p>",
            unsafe_allow_html=True,
        )

    helpers.show_flash()
    navigation.run()


main()
