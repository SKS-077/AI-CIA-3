# APP YOURSELF
### *What If You Were an AI?*

**Discover Yourself. Digitise Yourself. Interact With Yourself.**

A working **Personal AI Digital Twin** built with Python and Streamlit. You answer a structured
questionnaire about your personality, habits, priorities and goals; the agent analyses it, builds a
twin, reasons about your decisions with a weighted multi-criteria model, explains every score, and
adapts its weights from your feedback. Everything is stored in SQLite and survives a restart.

> **Academic note.** This is a CIA-3 project for the course *Artificial Intelligence*. The twin is a
> **simulation** built from self-reported data. It is not a clinically validated psychological
> assessment and it cannot predict human behaviour.

---

## Table of contents

1. [Problem statement](#1-problem-statement)
2. [Objectives](#2-objectives)
3. [Features](#3-features)
4. [Technology stack](#4-technology-stack)
5. [Agent architecture](#5-agent-architecture)
6. [Decision algorithm](#6-decision-algorithm)
7. [Database architecture](#7-database-architecture)
8. [Project structure](#8-project-structure)
9. [Installation](#9-installation)
10. [Running the application](#10-running-the-application)
11. [Optional Gemini layer](#11-optional-gemini-layer)
12. [Testing](#12-testing)
13. [Screenshots](#13-screenshots)
14. [Deployment](#14-deployment)
15. [Privacy, limitations and ethics](#15-privacy-limitations-and-ethics)
16. [Future enhancements](#16-future-enhancements)
17. [Git and GitHub](#17-git-and-github)
18. [Author and academic information](#18-author-and-academic-information)

---

## 1. Problem statement

Generic chatbots know nothing about the person using them: they answer from a global average.
Advice about *your* career, *your* study habits or *your* next decision needs a model of **you** -
your risk appetite, your planning style, what you value, and what you are trying to achieve.

The problem this project addresses is therefore:

> Can a small, explainable Python agent build a persistent model of an individual from structured
> self-report, use that model to simulate their decisions, justify each prediction numerically, and
> improve from their feedback - without a paid LLM API?

## 2. Objectives

1. Capture a structured multi-dimensional profile of a user and persist it.
2. Convert answers into interpretable personality dimensions with transparent scoring.
3. Generate a conversational "twin" that answers **only** from stored facts - never invented memories.
4. Simulate real-world decisions with a configurable weighted multi-criteria model.
5. Explain every prediction: per-criterion scores, weights, contributions, confidence and sensitivity.
6. Learn from user feedback by adjusting those weights, and prove the change in the analytics view.
7. Provide goal recommendations, personalised analytics and full data control (export/delete).
8. Remain fully functional without any external API key.

## 3. Features

| Module | What it does |
|---|---|
| **1 · Welcome & registration** | Landing page, registration, login/logout, PBKDF2 password hashing, multiple accounts, personalised dashboard |
| **2 · AI Identity Builder** | 21-signal questionnaire (sliders, selects, multiselects, free text); editable at any time; server-side validation |
| **3 · Personality Analyzer** | 8 dimensions (extraversion, intuition, risk, planning, collaboration, decisiveness, openness, ambition), radar + bar charts, per-source contribution table |
| **4 · Digital Twin Generator** | Twin identity page: avatar, archetype, voice sample, identity card, "what the twin actually knows", quick-ask |
| **5 · Twin Chat** | Persistent chat in SQLite, intent-aware answers, per-message reasoning trace and grounding facts, starter prompts |
| **6 · Decision Simulator** | Weighted scoring of 2-5 options, comparison chart, criterion matrix, explanation, confidence, sensitivity, feedback loop, history |
| **7 · Memory & Learning** | Profile, scores, weights, goals, scenarios, options, decisions, feedback and chat all persisted; exponential weight update from feedback |
| **8 · Goal Advisor** | Evidence-based goal recommendations, goal tracking with progress/status, add/delete goals |
| **9 · Analytics** | Interactions, decisions, agreement rate, criterion weights, selected facets, learning curve, activity feed - suppressed when data is insufficient |
| **10 · Settings & Privacy** | Edit profile, tune/reset weights, reset twin, delete chat/decisions, JSON export, delete account (cascading) |
| **11 · Daily Plan & Voice (extension)** | Persistent per-day plan generated from goals/priorities, check-off with goal-progress sync, carry-over of unfinished items, streak, last-7-days history, a spoken briefing, and browser voice input in chat |

## 4. Technology stack

| Layer | Choice |
|---|---|
| Language | Python 3.11+ (tested on 3.13) |
| Frontend | Streamlit with custom CSS (glassmorphism, neon accents, dark palette) |
| Agent logic | Pure Python modules (`agent/`) |
| Database | SQLite 3 (relational, foreign keys, cascading deletes) |
| Data processing | pandas |
| Visualisation | Plotly (radar, bar, donut, line) |
| AI/NLP | Rule-based reasoning + lexicon/facet ontology; **optional** Gemini API narrative layer |
| Security | `hashlib.pbkdf2_hmac` (SHA-256, 260k iterations, per-user salt) |
| Testing | pytest + Streamlit `AppTest` headless rendering |

## 5. Agent architecture

```
                       ┌──────────────────────────────┐
  user text  ────────► │ PERCEPTION  perception.py    │  intent · scenario type ·
                       │                              │  options · facets · urgency
                       └──────────────┬───────────────┘
                                      ▼
                       ┌──────────────────────────────┐
                       │ KNOWLEDGE BASE  memory.py    │  profile · personality ·
                       │  + RETRIEVAL                 │  weights · goals · feedback
                       └──────────────┬───────────────┘
                                      ▼
                       ┌──────────────────────────────┐
                       │ REASONING  reasoning.py      │  intent handlers, grounded
                       │                              │  answer composition
                       └──────────────┬───────────────┘
                                      ▼
                       ┌──────────────────────────────┐
                       │ DECISION  decision_engine.py │  weighted multi-criteria
                       │                              │  scoring + sensitivity
                       └──────────────┬───────────────┘
                                      ▼
                       ┌──────────────────────────────┐
                       │ ACTION  twin.py / pages      │  response, charts, DB write
                       └──────────────┬───────────────┘
                                      ▼
                       ┌──────────────────────────────┐
                       │ FEEDBACK  learning.py        │  exponential weight update
                       │  → UPDATED KNOWLEDGE BASE    │  + facet signals (EMA)
                       └──────────────────────────────┘
```

| File | Responsibility |
|---|---|
| `agent/knowledge.py` | Facet ontology, keyword lexicons, priority→facet map, scenario types |
| `agent/perception.py` | Intent classification, option extraction, facet detection, urgency |
| `agent/personality_analyzer.py` | Transparent dimension scoring, archetype, strengths/watch-outs |
| `agent/memory.py` | `KnowledgeBase`: profile management, preference vector, retrieval |
| `agent/decision_engine.py` | Criteria scoring, weighted totals, confidence, sensitivity |
| `agent/reasoning.py` | Grounded answers per intent, decision narrative |
| `agent/learning.py` | Feedback → weight + facet updates, learning curve reconstruction |
| `agent/recommendation.py` | Goal rules, daily focus |
| `agent/twin.py` | One full agent turn + persistence of simulated decisions |
| `agent/llm.py` | Optional Gemini narrative layer (grounded, never decides) |

## 6. Decision algorithm

For each option *o* and criterion *c*:

```
Score(o) = Σ_c  w_c · s_c(o)  /  Σ_c w_c        (missing criteria are imputed as 50)

s_preference(o) = 100 · Σ_f strength_f(o) · preference_f  /  Σ_f strength_f(o)  ×  breadth(o)
breadth(o)      = min(1, 0.55 + 0.15 · number_of_detected_facets)
s_goal(o)       = 100 · overlap(option facets, goal facet vector) + keyword bonus
s_risk(o)       = 100 − 100 · |risk_index(o) − risk_tolerance(user)|
s_priority(o)   = 100 · Σ_p weight_p · match(option, priorities[p]) / Σ_p weight_p
s_practical(o)  = 100 · (0.68 − 0.30·effort + 0.18·low_effort + 0.12·structure + 0.08·security)
```

Two deliberate safeguards make the model harder to game:

- **Neutral imputation** - if an option carries no signal for a criterion, that criterion is scored 50
  and flagged. Dropping it would renormalise the remaining weights and let a vaguely worded option win
  by avoiding evidence.
- **Evidence breadth** - a single detected facet cannot produce a perfect preference score, because one
  keyword is weak evidence of an overall fit.

Default weights: preference **0.30**, goal **0.25**, risk **0.20**, priority **0.15**,
practicality **0.10**. They are normalised, stored in `user_preferences`, and updated by feedback:

```
w_c' = clamp( w_c · exp( lr · signal_c ), 0.05, 0.45 )   then normalised to sum 1

signal_c = (score_c(target option) − score_c(predicted option)) / 100
lr       = 0.06 (correct) · 0.10 (incorrect) · 0.18 (different choice)
```

**Confidence** combines profile completeness, criterion coverage and the margin between the top two
options. **Sensitivity** re-runs the model with each weight increased by 80% and reports which single
criterion would flip the winner - a compact, explainable robustness check.

## 7. Database architecture

```
users ─┬─< user_profiles        (1:1)
       ├─< personality_scores   (1:N, latest used)
       ├─< user_preferences     (weights + learned facet signals)
       ├─< user_goals
       ├─< decision_scenarios ─< decision_options
       │                       └< decision_history ─< user_feedback
       ├─< chat_history
       └─< daily_plans ─< daily_plan_items
```

| Table | Purpose |
|---|---|
| `users` | Account, unique username/email, PBKDF2 hash, timestamps |
| `user_profiles` | Questionnaire JSON + denormalised display fields (unique per user) |
| `personality_scores` | 8 dimension scores, completeness, confidence, archetype, full analysis JSON |
| `user_preferences` | Adaptive `criterion_weight` and learned `facet_signal` values |
| `user_goals` | Title, category, horizon, rationale, source, progress, status |
| `decision_scenarios` | Scenario text, detected type, urgency |
| `decision_options` | Option label, position, detected facets |
| `decision_history` | Predicted option, confidence, full score JSON, explanation |
| `user_feedback` | Verdict, actual choice, note, weight deltas applied |
| `chat_history` | Role, content, intent, reasoning metadata |
| `daily_plans` | One row per user per calendar day (`UNIQUE(user_id, plan_date)`) |
| `daily_plan_items` | Position, title, reason, kind, optional `goal_id`, done, completed_at |

All child tables use `ON DELETE CASCADE`, so deleting an account removes every trace. The schema is
created automatically on first run from `database/schema.sql`.

## 8. Project structure

```
APP-YOURSELF/
├── app.py                     # entry point: auth gate, sidebar, navigation
├── config.py                  # all tunables, paths, weights, disclaimers
├── requirements.txt
├── README.md
├── .env.example
├── .gitignore
├── .streamlit/config.toml     # dark theme
├── agent/
│   ├── __init__.py
│   ├── knowledge.py           # facet ontology + lexicons (added module)
│   ├── perception.py
│   ├── reasoning.py
│   ├── decision_engine.py
│   ├── memory.py
│   ├── learning.py
│   ├── personality_analyzer.py
│   ├── recommendation.py
│   ├── daily_plan.py          # daily plan generator, checkout, streak (extension)
│   ├── twin.py                # twin generator + action layer
│   └── llm.py                 # optional Gemini layer
├── database/
│   ├── __init__.py
│   ├── db.py
│   └── schema.sql
├── views/
│   ├── dashboard.py
│   ├── daily_plan.py          # daily plan + spoken briefing (extension)
│   ├── identity_builder.py
│   ├── personality.py
│   ├── digital_twin.py
│   ├── twin_chat.py           # Module 5 (chat)
│   ├── decision_simulator.py
│   ├── goal_advisor.py
│   ├── analytics.py
│   └── settings.py
├── utils/
│   ├── authentication.py
│   ├── helpers.py
│   ├── session.py
│   ├── styling.py
│   ├── voice.py               # browser speech synthesis + recognition (extension)
│   └── voice_frontend/
│       └── index.html         # speech-recognition component
├── assets/logo.png
├── assets/avatar.png          # human avatar (sidebar, cards, chat)
├── screenshots/               # checklist + where to add captures
├── report/project_report.md   # CIA-3 report
├── report/test_report.md      # executed test results
└── tests/
    ├── conftest.py
    ├── test_authentication_and_db.py
    ├── test_agent.py
    └── test_pages.py
```

> Page modules live in **`views/`**, not `pages/`. Streamlit automatically discovers a folder named
> `pages/` and lists every script in the sidebar - and runs it directly, bypassing the login gate -
> before `st.navigation` is ever reached. Naming the folder `views/` removes that bypass.

## 9. Installation

Python 3.11 or newer is required.

```bash
# 1. clone or unzip the project, then enter it
cd APP-YOURSELF

# 2. create and activate a virtual environment
python -m venv .venv
# Windows (PowerShell / Git Bash)
.venv\Scripts\activate
# macOS / Linux
source .venv/bin/activate

# 3. install dependencies
pip install -r requirements.txt
```

Optional configuration:

```bash
cp .env.example .env      # then edit .env if you want the Gemini layer
```

## 10. Running the application

```bash
streamlit run app.py
```

The app opens at <http://localhost:8501>. On first run it creates `data/appyourself.db` automatically.

**Demo account** (all values are clearly labelled sample data):

```
username: demo_twin
password: DemoTwin#2026
```

or click **"Explore the demo twin (sample data)"** on the landing page.

Typical first session:

1. Create an account → **AI Identity Builder** → fill the questionnaire → save.
2. **Personality Analysis** → inspect the eight dimensions and how each was computed.
3. **Twin Chat** → ask "What are my strongest qualities?" and open *Why this answer*.
4. **Decision Simulator** → load an example → run it → submit feedback and watch the weights change.
5. **Daily Plan** → check an item off, watch goal progress move, then press *Speak my briefing*.
6. **Analytics** → see the agreement rate, learning curve and plan consistency.
7. **Settings & Privacy** → export your JSON, then try reset/delete.

## 11. Optional Gemini layer and browser voice

The agent is **rule-based by default** and works with no API key. If `GEMINI_API_KEY` is set, Gemini
only **re-voices** the already-grounded answer in the user's communication style. It receives the
profile context and the deterministic draft, is instructed never to add facts, and any failure
(missing key, quota, network) silently falls back to the rule-based text.

```env
GEMINI_API_KEY=your_key_here
GEMINI_MODEL=gemini-2.0-flash
```

Get a key at <https://aistudio.google.com/app/apikey>. The key is read from the environment only -
never stored in SQLite, never rendered in the UI, never committed.

### Browser voice (extension)

Voice is implemented entirely in the browser - no key, no upload, no extra dependency:

- **Speak** - `speechSynthesis` reads the daily briefing, the twin's voice sample and the last chat
  reply. Works in Chrome, Edge and Safari; nothing leaves the machine.
- **Voice questions** - `SpeechRecognition` (Chrome/Edge) transcribes speech into Twin Chat, and the
  transcript is inserted as your next message. Unsupported browsers show a clear message and the
  typed input keeps working, so voice never blocks the app.

The speech-recognition UI is a small local Streamlit component (`utils/voice_frontend/index.html`) that
uses Streamlit's component protocol directly.

## 12. Testing

```bash
pytest -q                 # full suite
pytest -q tests/test_agent.py -v
```

The suite covers registration/login, password hashing, validation, profile creation and editing,
personality scoring (including the arithmetic of contributions), preference retrieval, decision
making, explanation completeness, feedback processing, adaptive learning, daily plan generation,
completion, carry-over and streaks, persistence across connections, cascading data deletion, JSON
export, chat persistence, and a **headless render of all ten pages** using Streamlit's `AppTest`.
Current result: **53 passed**.

See [`report/test_report.md`](report/test_report.md) for executed results and a manual test script.

## 13. Screenshots

The capture checklist lives in [`screenshots/README.md`](screenshots/README.md) and covers the
welcome page, registration/login, identity builder, personality analysis, twin profile, twin chat,
decision simulation, decision explanation, adaptive-learning feedback and the analytics dashboard.

Place PNG files in `screenshots/` using the documented names; the report references that folder.

## 14. Deployment

The app is Streamlit Community Cloud compatible.

1. Push the repository to GitHub (public, or private with Streamlit access).
2. Go to <https://share.streamlit.io> → **New app** → select repo, branch and `app.py`.
3. Python version: 3.11+ (as configured by `requirements.txt`).
4. Optional: add `GEMINI_API_KEY` under **Settings → Secrets** instead of `.env`.

Deployment-specific notes:

- **Do not commit** `.env`, `data/*.db` or `.streamlit/secrets.toml` (all ignored).
- Community Cloud containers have an ephemeral filesystem: SQLite resets when the app sleeps or
  redeploys. For a graded demo this is acceptable; for persistence use a mounted volume or migrate to
  Postgres/Supabase.
- No environment variable is required for the core app.

> Deployment is documented here as a procedure. The project has been verified **locally**; it has not
> been published to Community Cloud as part of this delivery.

## 15. Privacy, limitations and ethics

- Passwords: PBKDF2-SHA256, 260,000 iterations, unique 16-byte salt per account, constant-time compare.
- Every query is scoped by `user_id` read from the session, never from user input.
- Chat, decisions and profiles are local to the SQLite file; deletion cascades through all tables.
- Full JSON export is available from Settings.
- The profile is a **self-report heuristic**, not a psychometric instrument; the UI labels it as such.
- Predictions are simulations with explicit confidence and disclaimers; the app never claims to know
  what a person will actually do.
- The optional LLM layer is fenced: it may re-word, never decide, and never add facts.
- Voice runs client-side. Speech synthesis is widely supported, but speech **recognition** requires
  Chrome or Edge and microphone permission, so typed input remains the primary interaction path.

## 16. Future enhancements

- Replace keyword lexicons with sentence embeddings while keeping the same explainable scoring layer.
- Add temporal modelling (mood/context per decision) and outcome tracking after a prediction.
- Multi-twin comparison, "what would my friend do" scenarios.
- PostgreSQL/Supabase backend plus proper migrations for multi-user deployments.
- Exportable PDF personality report and shareable twin cards.
- Fine-tuned local model (e.g. Llama via Ollama) as an offline narrative layer.

## 17. Git and GitHub

```bash
# inside the project folder
git init
git add .
git commit -m "feat: APP YOURSELF - personal AI digital twin (CIA-3)"

# create an empty repository on GitHub first, then:
git branch -M main
git remote add origin https://github.com/<your-username>/APP-YOURSELF.git
git push -u origin main

# later updates
git add .
git commit -m "docs: update report"
git push
```

Check before the first push:

```bash
git status --ignored      # .env and data/ must appear as ignored
```

## 18. Author and academic information

| Field | Value |
|---|---|
| Student name | _<Your Name>_ |
| Roll / registration number | _<Your Roll Number>_ |
| Course | Artificial Intelligence |
| Assignment | CIA-3 Practical Project |
| Programme / semester | _<Programme, Semester>_ |
| Faculty guide | _<Guide Name>_ |
| Institution | _<Institution Name>_ |
| Academic year | _<2025-26>_ |

Replace the placeholders above and in `report/project_report.md` before submission.

---

*Built with Python, Streamlit, SQLite and Plotly. Predictions are simulations, not certainties.*
