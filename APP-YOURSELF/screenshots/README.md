# Screenshot checklist

Ten captures are expected for the CIA-3 submission. Save each PNG in this folder using the exact
file name below, so the report links keep working.

Recommended setup before capturing:

- Run `streamlit run app.py` and use the **demo account** (`demo_twin` / `DemoTwin#2026`), or your own
  account with a complete profile plus at least two decisions and one feedback round.
- Browser zoom 100%, window width ≥ 1440 px, dark OS theme, sidebar expanded.
- Capture the browser content area only (no developer tools, no bookmarks bar).

| # | File name | Screen | What must be visible | Suggested state |
|---|---|---|---|---|
| 1 | `01_welcome.png` | Landing / welcome page | Logo + wordmark, tagline, "APP YOURSELF" gradient title, auth card, agent-cycle strip | Logged out |
| 2 | `02_login_register.png` | Registration & login | Create-account tab with filled fields and the simulation-consent checkbox | Logged out |
| 3 | `03_identity_builder.png` | AI Identity Builder | Several questionnaire sections, sliders, priorities and goals | Profile filled |
| 4 | `04_personality_analysis.png` | Personality Analysis | Radar chart, dimension ranking bar chart, archetype card, completeness | Profile analysed |
| 5 | `05_twin_profile.png` | AI Twin Profile | Avatar, archetype, identity card, voice sample, dimension chips | Profile analysed |
| 6 | `06_twin_chat.png` | Twin Chat | User question, twin answer and the opened *Why this answer* trace | ≥ 2 chat turns |
| 7 | `07_decision_simulation.png` | Decision Simulation | Scenario form, predicted-choice card, option comparison chart | One simulation run |
| 8 | `08_decision_explanation.png` | Decision explanation | Criterion matrix, narrative with weights, reasoning trace expanded | Same simulation |
| 9 | `09_feedback_learning.png` | Adaptive learning feedback | Verdict radio, weight-before/after table, success message | Feedback submitted |
| 10 | `10_analytics_dashboard.png` | Analytics Dashboard | KPI cards, radar, agreement donut, learning curve, activity table | ≥ 1 feedback round |

## Optional extras (useful for the viva)

- `11_daily_plan.png` — today's plan with checked items, streak, progress ring and the *Speak my briefing* button.
- `12_voice_chat.png` — the *Ask by voice* block in Twin Chat and the *Listen* button under a reply.
- `13_goal_advisor.png` — recommendations with evidence and the progress chart.
- `14_settings_privacy.png` — weight sliders, export button, delete-account confirmation.
- `15_database_rows.png` — SQLite viewer showing `decision_history` / `user_feedback` / `daily_plan_items`.

Voice captures need Chrome or Edge and microphone permission; if the browser blocks the microphone,
capture the typed fallback instead and note it in the report.

## How to capture

- Windows: `Win + Shift + S`
- macOS: `Cmd + Shift + 4`
- Browser extension: *GoFullPage* for full-page captures

After capturing, check every image is legible at 50% zoom and that no password or API key is visible
anywhere in the frame.
