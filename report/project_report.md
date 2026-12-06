# APP YOURSELF
## What If You Were an AI?
### Personal AI Digital Twin - Intelligent Agent Development

| Field | Detail |
|---|---|
| Course | Artificial Intelligence |
| Assessment | CIA-3 Practical Project |
| Student name | _<Your Name>_ |
| Roll / registration number | _<Your Roll Number>_ |
| Programme / semester | _<Programme, Semester>_ |
| Faculty guide | _<Guide Name>_ |
| Institution | _<Institution Name>_ |
| Academic year | _<2025-26>_ |
| Technology | Python 3.11+, Streamlit, SQLite, pandas, Plotly |
| Repository | `https://github.com/<your-username>/APP-YOURSELF` |

---

## Abstract

*APP YOURSELF* is a working Intelligent Agent that builds a persistent, explainable digital
representation of one person and reasons from it. The user answers a structured questionnaire about
personality, habits, risk appetite, priorities and goals. A transparent scoring layer converts those
answers into eight interpretable dimensions. A rule-based agent then perceives a question, retrieves
the relevant parts of the stored profile, and either answers in the user's communication style or
simulates a decision using a weighted multi-criteria model over the stated options. Every prediction
exposes its per-criterion scores, weights, contributions, confidence and sensitivity, and the user's
verdict on a prediction adjusts those weights - the change is stored in SQLite and visualised in the
analytics dashboard. The application runs locally with no paid API key; an optional Gemini layer can
re-voice answers but never decides anything. The result is a demonstrable agent whose reasoning can be
audited line by line rather than a chatbot whose answers arrive from an opaque model.

---

## 1. Introduction

A chatbot answers from a global average; it does not know who is asking. Personalised advice - about a
career move, a study plan, or tonight's choice between a party and revision - depends on a model of the
individual: how much risk they tolerate, how they plan, what they value, and what they are trying to
achieve.

This project implements that model as software. It is deliberately built as an **agent**, not a
wrapper around a language model: it has perception, a knowledge base, retrieval, a reasoning layer, a
decision engine, an action layer and a learning loop, each in a separate Python module. The language
model is optional and fenced off; remove the API key and every feature still works.

The application is called *APP YOURSELF*, with the tagline *"Discover Yourself. Digitise Yourself.
Interact With Yourself."* Its interface is a dark, futuristic dashboard built with Streamlit and custom
CSS: midnight and violet palette, glassmorphism panels, neon highlights and Plotly charts.

## 2. Problem statement

> Given only structured self-report, can a small explainable agent build a persistent model of a
> person, simulate their choices, justify each prediction numerically, and improve from their
> feedback - without a paid API or a black-box model?

Sub-problems addressed:

1. **Representation** - how to turn free-form answers into dimensions that can be reasoned about.
2. **Retrieval** - which parts of the profile matter for a given question.
3. **Decision** - how to compare options against a person rather than against a generic ideal.
4. **Explanation** - how to show exactly why one option was chosen.
5. **Adaptation** - how to change the model when the person says it was wrong, without destroying it.
6. **Ethics** - how to keep the output clearly labelled as a simulation and keep the data removable.

## 3. Objectives

1. Capture and persist a multi-dimensional personal profile with validated input.
2. Score that profile on eight interpretable dimensions with full transparency.
3. Generate a conversational twin that answers only from stored facts.
4. Simulate decisions with a configurable weighted multi-criteria model.
5. Explain every prediction (criteria, weights, contributions, confidence, sensitivity).
6. Learn from feedback by adjusting weights and facet signals, and show the change.
7. Recommend goals and a daily focus derived from stored evidence.
8. Provide analytics that hide themselves when data is insufficient.
9. Give the user full control: edit, export and delete everything.
10. Run fully offline with an optional LLM narrative layer.

## 4. Existing system and its limitations

| Existing approach | Limitation for this problem |
|---|---|
| General-purpose chatbots (ChatGPT-style) | No durable, inspectable model of *the individual*; different answers each session; no numeric justification |
| Personality quizzes / MBTI-style tests | Produce a static label, no reasoning, no memory, no adaptation, no decision support |
| Recommendation engines | Optimise engagement, not personal decisions; opaque collaborative filtering |
| Rule-based expert systems | Explainable, but usually domain-specific and with no personal memory |
| Journaling / habit apps | Store data but do not reason over it or simulate choices |
| Commercial "digital twin" platforms | Closed source, require cloud accounts and payment, unsuitable for an academic demonstration |

The gap: an **explainable, persistent, local, adaptive** personal decision agent that a student can
demonstrate and defend in a viva.

## 5. Proposed system

*APP YOURSELF* combines four ideas:

1. **A structured self-model** - 21 questionnaire signals, scored into 8 dimensions by explicit
   weighted blends (not a neural network).
2. **A shared facet vocabulary** - 22 behavioural facets (social, security, structure, learning,
   career, risk, …). Both the person and the option wording are projected onto the same vocabulary,
   which is what makes "attend the party" comparable to "high extraversion".
3. **A weighted decision model** - five criteria (preference, goal, risk, priority, practicality),
   normalised weights, neutral imputation for missing evidence, confidence and sensitivity.
4. **A closed feedback loop** - the user's verdict on a prediction updates those weights with a small,
   auditable exponential rule and is stored with the delta.

Everything is persisted relationally, so a restart changes nothing.

## 6. System architecture

### 6.1 Layered view

```
┌─────────────────────────────────────────────────────────────────────┐
│ PRESENTATION  app.py + views/*.py (Streamlit, custom CSS, Plotly)    │
├─────────────────────────────────────────────────────────────────────┤
│ AGENT         perception → memory → reasoning → decision → twin      │
│               learning ← feedback                                    │
├─────────────────────────────────────────────────────────────────────┤
│ KNOWLEDGE     knowledge.py (facet ontology, lexicons, scenario types)│
├─────────────────────────────────────────────────────────────────────┤
│ PERSISTENCE   database/db.py + schema.sql (SQLite, foreign keys)     │
├─────────────────────────────────────────────────────────────────────┤
│ PLATFORM      Python 3.11+, pandas, Plotly, hashlib (PBKDF2)         │
└─────────────────────────────────────────────────────────────────────┘
```

### 6.2 Module responsibilities

| Module | Responsibility | Key public function |
|---|---|---|
| `agent/perception.py` | Intent, scenario type, option extraction, facets, urgency | `perceive(text)` |
| `agent/knowledge.py` | Facet ontology, keyword lexicons, priority→facet map | `detect_facets(text)` |
| `agent/personality_analyzer.py` | 8-dimension scoring with per-source contributions | `analyze(answers)` |
| `agent/memory.py` | Load profile/scores/weights/goals; preference vector; retrieval | `KnowledgeBase(user_id)` |
| `agent/reasoning.py` | Intent handlers, grounded answer composition, narrative | `answer_question(percept, kb)` |
| `agent/decision_engine.py` | Criteria, weighted totals, confidence, sensitivity | `simulate(kb, text, options)` |
| `agent/learning.py` | Weight + facet updates from feedback; learning curve | `apply_feedback(...)` |
| `agent/recommendation.py` | Goal rules and daily focus | `recommend_goals(kb)` |
| `agent/daily_plan.py` | Daily plan generation, check-off, carry-over, streak, briefing text | `ensure_today(user_id, kb)` |
| `agent/twin.py` | One full agent turn; persists simulated decisions | `generate_reply(kb, text)` |
| `agent/llm.py` | Optional Gemini re-voicing (never decides) | `enhance(kb, q, draft)` |

### 6.3 Data flow of one chat turn

1. `views/twin_chat.py` receives the message and stores it in `chat_history`.
2. `twin.generate_reply` calls `perception.perceive` → intent, options, facets, urgency.
3. `reasoning.answer_question` dispatches to the matching handler with a fresh `KnowledgeBase`.
4. If the intent is a decision and ≥ 2 options are detected, `decision_engine.simulate` runs.
5. The handler composes an answer and a reasoning trace; `twin` appends the simulation caveat.
6. `twin` saves the simulation to `decision_scenarios` / `decision_options` / `decision_history`.
7. The page stores the assistant reply with its reasoning metadata.
8. Later, the user's verdict calls `learning.apply_feedback`, which updates `user_preferences` and
   stores the delta in `user_feedback`.

## 7. Intelligent agent methodology

The project implements the classic agent cycle and makes each stage a separate file, so the viva can
walk through it in order.

```
PERCEPTION → KNOWLEDGE BASE → RETRIEVAL → REASONING → DECISION
           → ACTION → USER FEEDBACK → ADAPTIVE LEARNING → UPDATED KNOWLEDGE BASE
```

**Perception.** Rule-based classification avoids a dependency on a model: 10 intent patterns,
9 scenario domains with keyword lexicons, 4 option-extraction strategies, an urgency lexicon and
22 facet detectors.

**Knowledge representation.** A facet ontology with 22 dimensions and ~250 surface forms, plus explicit
mappings from the eight personality dimensions and the eight possible priorities into that space.
The same vocabulary describes the option, so the comparison is meaningful.

**Retrieval.** A 15-entry preference index ranks stored attributes by relevance to the query: facet
overlap plus alias matching, with graceful fallback to the most polarised dimensions.

**Reasoning.** Ten intent handlers, each with a deterministic template that inserts stored values.
Communication style changes the voice (direct, warm, analytical, playful). Nothing is invented: if a
fact is absent, the twin says what it does not know.

**Decision.** Five criteria, normalised weights, neutral imputation, breadth discount, confidence and
sensitivity analysis (section 8.3).

**Learning.** Two channels: criterion weights (fast, exponential) and facet signals (slow, EMA), both
stored in SQLite and resettable.

**Why rule-based?** Explainability and offline operation. Every prediction can be decomposed into
`weight × score` and every score into keyword evidence. A transformer would give richer language but
would destroy the auditability that this assignment explicitly asks for. The optional Gemini layer is
therefore restricted to re-voicing.

## 8. Algorithms

### 8.1 Personality scoring

Each dimension *D* is a weighted blend of explicit answers:

```
score_D = Σ_i  v_i · w_i  /  Σ_i w_i          (missing sources excluded, weights renormalised)
```

Example - `planning`:

| Source | Anchor | Weight |
|---|---|---|
| Planning slider | 0-100 value | 0.55 |
| Study habit | Fixed timetable 90 · Plan roughly 62 · Last-minute 22 · Whenever 30 | 0.25 |
| Decision style | 100 − decision-style score (analyse every option = 12 → 88) | 0.20 |

Every contribution is returned to the UI, so the displayed figure can be recomputed by hand. The
analysis also produces an archetype, strengths, watch-outs, completeness and confidence.

### 8.2 Facet detection

Keyword lexicons with boundary-aware regex (`\bkeyword\w{0,3}\b`, so "art" does not match "start"):

```
strength_facet = 1 − 0.55 ^ (number of distinct matching keywords)
```

Saturation prevents repetition from dominating; one hit already counts (0.45).

### 8.3 Decision scoring

```
Score(o) = Σ_c w_c · s_c(o) / Σ_c w_c

s_preference(o) = 100 · Σ_f strength_f · pref_f / Σ_f strength_f  ×  min(1, 0.55 + 0.15·|facets|)
s_goal(o)       = 100 · overlap(facets, goal facet vector) + 12 · |shared goal tokens|
s_risk(o)       = 100 − 100 · |risk_index(o) − risk_tolerance|
s_priority(o)   = 100 · Σ_p weight_p · match(o, priorities[p]) / Σ_p weight_p
s_practicality(o) = 100 · (0.68 − 0.30·effort + 0.18·low_effort + 0.12·structure + 0.08·security)
risk_index(o)   = clamp01(0.5 + 0.55 · (upside − downside))
```

Two safeguards:

- **Neutral imputation** - missing criterion evidence is scored 50 and flagged, instead of being
  dropped. Dropping it would renormalise the remaining weights and let a vaguely worded option win by
  avoiding evidence.
- **Evidence breadth** - a single detected facet cannot yield a perfect preference score.

**Confidence**:

```
confidence = clamp(0.25 + 0.30·completeness + 0.22·coverage + 0.0015·margin, 0.20, 0.95)
```

where coverage is the fraction of criterion cells with real (non-imputed) evidence.

**Sensitivity**: each weight is increased by 80%, weights are renormalised, and the winner is
recomputed. If the winner changes, the explanation reports which single criterion would flip the
outcome - a compact robustness check that is easy to defend.

### 8.4 Adaptive learning

```
w_c' = clamp( w_c · exp( lr · signal_c ), 0.05, 0.45 )   then normalised to sum 1

signal_c = (score_c(target option) − score_c(predicted option)) / 100
lr       = 0.06 correct · 0.10 incorrect · 0.18 different choice
```

Facet signals use an EMA toward the chosen option's facets:

```
signal_f' = signal_f · (1 − α) + strength_f · α ,  α = 0.15 / 0.20 / 0.35
```

Weights and signals are stored in `user_preferences`; every event stores its delta in `user_feedback`,
which lets the analytics page reconstruct the whole weight trajectory.

### 8.5 Recommendation rules

Goal suggestions are fired by profile predicates, each with its own evidence string, for example:
`planning < 55` → weekly planning ritual; `extraversion < 45 and "Relationships" ∈ priorities` →
one low-pressure social contact per week; `risk ≥ 60 and "Financial security" ∈ priorities` → risk
budget; `decisiveness < 55` → ten-minute rule; `ambition ≥ 62 and no Career goal` → define one career
milestone. A match score (50-97) ranks them, and existing goal titles are filtered out.

### 8.6 Password hashing

```
PBKDF2-HMAC-SHA256, 260,000 iterations, 16-byte random salt per user
stored as: pbkdf2_sha256$iterations$salt_hex$digest_hex
verification: hmac.compare_digest
```

## 9. Database design

### 9.1 Entity-relationship view

```
users (1) ─── (1) user_profiles
  │
  ├── (1:N) personality_scores
  ├── (1:N) user_preferences        UNIQUE(user_id, kind, key)
  ├── (1:N) user_goals
         ├── (1:N) decision_scenarios ─── (1:N) decision_options
       │        └── (1:N) decision_history ─── (1:N) user_feedback
       ├── (1:N) chat_history
       └── (1:N) daily_plans ─── (1:N) daily_plan_items
```

### 9.2 Tables

| Table | Key columns | Notes |
|---|---|---|
| `users` | id PK, username UNIQUE, email UNIQUE, password_hash | NOCASE uniqueness, timestamps |
| `user_profiles` | id PK, user_id FK UNIQUE, answers_json | full questionnaire as JSON + denormalised display fields |
| `personality_scores` | id PK, user_id FK, 8 REAL scores, completeness, confidence, details_json | history kept; latest is used |
| `user_preferences` | user_id FK, kind, key, value | adaptive weights + learned facet signals |
| `user_goals` | user_id FK, title, category, horizon, progress, status | profile-sourced and advisor-sourced |
| `decision_scenarios` | user_id FK, scenario_text, scenario_type, urgency | one per simulation |
| `decision_options` | scenario_id FK, label, position, facets_json | exact option wording and facets used |
| `decision_history` | scenario_id FK, user_id FK, chosen_label, confidence, scores_json | full result for replay |
| `user_feedback` | decision_id FK, feedback_type, actual_choice, weight_delta_json | audit trail of learning |
| `chat_history` | user_id FK, role, content, intent, meta_json | reasoning metadata per reply |
| `daily_plans` | user_id FK, plan_date, generated_at | `UNIQUE(user_id, plan_date)` - one plan per day |
| `daily_plan_items` | plan_id FK, user_id FK, position, title, reason, kind, goal_id FK, done | goal items use `ON DELETE SET NULL` |

### 9.3 Integrity and normalisation

- `PRAGMA foreign_keys = ON` on every connection; all child tables use `ON DELETE CASCADE`.
- `UNIQUE` on username, email and `user_profiles.user_id`; `UNIQUE(user_id, kind, key)` on preferences.
- All writes go through parameterised SQL; no string interpolation of user input.
- Every read is scoped by `user_id` taken from the session, never from a request parameter.
- Indexes on `(user_id, measured_at)`, `(user_id, created_at)` and goals.
- The schema is idempotent (`CREATE TABLE IF NOT EXISTS`) and applied automatically at start-up.

## 10. Implementation

### 10.1 Structure

The folder layout follows the brief, with three added agent modules: `agent/knowledge.py` (the ontology
is large enough to deserve its own file), `agent/twin.py` (the action layer that assembles a full turn)
and `agent/daily_plan.py` (the extension module). `utils/session.py` separates Streamlit session state
from credential logic so authentication can be tested without a UI, and `utils/voice.py` isolates the
browser voice layer.

### 10.2 Interface

- **Landing / auth gate**: logo, gradient hero with the tagline, feature grid, sign-in and registration
  tabs, one-click demo account, and an agent-cycle strip.
- **Sidebar**: brand block, user card with archetype and completeness, grouped navigation, sign-out.
- **Glassmorphism system** in `utils/styling.py`: CSS variables, radial background, bordered
  containers re-styled as glass, gradient buttons with hover lift, neon focus rings, styled tabs,
  expanders, metrics, chat bubbles and dataframes, custom stat/identity cards, and subtle
  fade/pulse animations.
- **Charts** share one Plotly theme: transparent paper, neon colourway, dark hover labels.

### 10.3 Interaction details that matter

- Every page guards on authentication and on profile existence, and explains what is missing instead
  of rendering empty charts.
- The identity builder validates on the server (name length, ≥ 2 tags, ≥ 1 hobby, ≥ 1 priority, ≥ 1
  goal) and never partially saves.
- Options can be extracted from free text, or suggested per scenario type when extraction fails - the
  user always sees and edits the exact options before scoring.
- The decision page stores each simulation, so history and feedback survive a restart.
- Analytics says "hidden until at least one verdict" instead of showing a 0% agreement rate.
- Deletion flows require an explicit confirmation and cascade through every table.
- The Daily Plan is generated once per calendar day and stored. Checking an item off advances the
  linked goal by 5 points (and un-checking restores it); up to two unfinished items carry over to the
  next day's plan; regeneration keeps completed work and respects the five-item cap.
- Voice is optional and browser-side: speech synthesis reads the briefing, the twin's greeting and the
  last chat reply, while speech recognition turns a spoken question into a chat message. Every voice
  surface has a typed fallback and a visible capability message.

### 10.4 Optional LLM layer

`agent/llm.py` calls the Gemini `generateContent` REST endpoint with `urllib` (no extra dependency).
The prompt contains the profile context, the user's question and the deterministic draft, with
instructions to keep every number and add no facts. Failures are swallowed and the rule-based answer
is used; the settings page only ever shows whether a key is configured.

### 10.5 Extension - Daily Plan and browser voice

The Daily Plan closes the gap between "advice" and "a plan". Its generator is deterministic and
evidence-based: carry-over of up to two unfinished items, the two least advanced active goals, the
top-ranked priority, and one advisor rule - capped at five items and stored per day. Completion is
persisted per item, mirrored into goal progress, and summarised as a streak (consecutive days where
every item was completed). The **spoken briefing** converts the same structure into plain text for
`speechSynthesis`, which keeps the text free of markdown so it reads naturally.

Voice input uses a small local Streamlit component (`utils/voice_frontend/index.html`) that talks to the
host through the component protocol: `streamlit:componentReady`, `streamlit:setFrameHeight` and
`streamlit:setComponentValue`. Recognition uses the browser's `SpeechRecognition` API; nothing is
uploaded, and unsupported browsers disable the button with an explanation instead of failing silently.

## 11. Results

### 11.1 Sample run (demo profile, values from an actual execution)

Demo profile: openness 88, planning 74, ambition 70, risk appetite 56, extraversion 44, decisiveness
40, collaboration 36, intuition 25 → archetype **"The Quiet Strategist"**.

Scenario: *"My friends invited me to a party tonight, but my exam is in three days and I have two
chapters left to revise."* Urgency 80%.

| Option | Preference | Goal | Risk | Priority | Practicality | **Score** |
|---|---|---|---|---|---|---|
| Stay home and revise | 66 | 9 | 89 | 30 | 68 | **51.3** |
| Go for an hour then study | 70 | 8 | 50 (neutral) | 26 | 68 | **43.7** |
| Attend the party | 31 | 0 | 50 (neutral) | 0 | 68 | **26.1** |

Prediction: **Stay home and revise**, 7.6 points ahead, confidence **75%**. The explanation names
preference alignment (19.9 pts) and risk compatibility (17.8 pts) as the drivers, and the sensitivity
check reports that if goal alignment mattered ~80% more, the party would win instead - a useful,
honest caveat rather than a false certainty.

Feedback "I would choose something else → Attend the party" produced:

| Criterion | Before | After |
|---|---|---|
| Preference alignment | 30.0% | 28.4% |
| Goal alignment | 25.0% | 27.1% |
| Risk compatibility | 20.0% | 18.8% |
| Priority alignment | 15.0% | 15.7% |
| Practicality | 10.0% | 10.1% |

and a learned facet signal (`social 0.50 → 0.48`), all stored in `user_preferences` /
`user_feedback`. The analytics page plots that trajectory.

### 11.2 What the implementation demonstrates

- Registration, login, logout, multiple accounts, PBKDF2 hashing.
- Full questionnaire with validation, persistence and later editing.
- Eight-dimension analysis whose arithmetic can be verified from the contribution table.
- A twin that refuses to invent a profile and cites the facts it used.
- Decisions with numeric per-criterion evidence, confidence and sensitivity.
- Learning that visibly changes subsequent predictions.
- Goals, analytics and complete data control (export, reset, delete).
- A visual identity consistent with a commercial AI product.

## 12. Testing

`pytest -q` → **53 passed in 61.41s** (0 failures, 0 skips), covering authentication, password
hashing, validation, profile CRUD, personality arithmetic, retrieval ranking, decision outcomes,
explanation completeness, feedback handling, adaptive learning, daily plan generation, carry-over,
completion and streaks, persistence across connections, cascading deletion, JSON export, chat
persistence and **headless execution of all ten pages**.

Four defects were found and fixed during testing, including a crash in the explanation layer and a
modelling flaw where vaguely worded options could win by skipping criteria. Full detail, the list of
cases and a manual viva test script are in [`test_report.md`](test_report.md).

Manual verification: the app was started with `streamlit run app.py`, answered
`HTTP 200` on `/_stcore/health`, and every page was exercised through Streamlit's `AppTest` runner.
Screenshot capture is a documented manual step - see [`../screenshots/README.md`](../screenshots/README.md).

## 13. Limitations

1. **Self-report only.** The profile is what the user says about themselves; there is no behavioural
   observation or longitudinal data. Scores are heuristics, not psychometrics.
2. **Keyword perception.** Facet detection depends on wording; an option described in unusual words
   may carry no signal. Mitigated by visible "neutral (50)" flags, but still a limitation.
3. **Small ruleset.** Recommendations come from ~11 rules, not from learning over a population.
4. **SQLite.** Perfect for a local demonstration; not for concurrent multi-user deployment, and
   Community Cloud's filesystem is ephemeral.
5. **No outcome tracking.** The app learns from *stated* preference, not from what actually happened
   after a choice.
6. **Optional LLM not exercised live** in this environment (no key); the fallback path is tested.
7. **No browser pixel testing.** Pages are verified by headless execution, not by screenshot diffing.
8. **Voice depends on the browser.** Speech synthesis is broadly supported, but speech recognition
   needs Chrome or Edge plus microphone permission, so typing remains the primary input path.
9. **Plans are generated, not negotiated.** The daily plan is a rule-based draft; it does not yet
   reschedule automatically around meetings or changing energy levels.

## 14. Conclusion

The project set out to answer whether a small, explainable agent could model a person well enough to
simulate their choices and improve from their feedback, without a paid API. The delivered application
does that end to end: a validated questionnaire produces an interpretable eight-dimension profile; a
rule-based agent perceives questions, retrieves only relevant facts and answers in the user's voice; a
weighted multi-criteria engine scores competing options and exposes every number behind its
prediction; and a small, documented learning rule adjusts those weights when the user disagrees, with
the change stored and plotted.

The engineering choices are as important as the features: modular agent stages, a shared facet
ontology, neutral imputation so vague options cannot cheat, explicit confidence and sensitivity, and
an LLM layer that is optional and forbidden from adding facts. The result is not a chatbot with a
personality prompt - it is an auditable decision agent with persistent memory, which is exactly what a
CIA-3 project in Artificial Intelligence should demonstrate.

## 15. Future scope

1. **Embedding-based perception** (sentence embeddings) while keeping the same explainable scoring.
2. **Outcome tracking**: ask the user later what happened, and learn from real outcomes, not just
   stated preferences.
3. **Contextual states**: mood, sleep, deadline pressure as temporary modifiers.
4. **Multi-twin comparison** and "what would my mentor do" counterfactuals.
5. **PostgreSQL/Supabase migration** with proper migrations for a real multi-user deployment.
6. **Local LLM narrative layer** (Ollama) for offline natural language.
7. **Exportable PDF report** and shareable twin cards for presentations.
8. **Calibration study**: compare predictions with a diary of real choices and report accuracy with
   confidence intervals.

## 16. References

1. Russell, S. & Norvig, P. *Artificial Intelligence: A Modern Approach*, 4th ed., Pearson, 2021 -
   agent architectures, rational agents.
2. Wooldridge, M. *An Introduction to MultiAgent Systems*, 2nd ed., Wiley, 2009 - agent cycles.
3. Streamlit documentation - <https://docs.streamlit.io>
4. Plotly Python documentation - <https://plotly.com/python/>
5. SQLite documentation, foreign keys and cascading deletes - <https://sqlite.org/foreignkeys.html>
6. Python `hashlib` documentation, PBKDF2 - <https://docs.python.org/3/library/hashlib.html>
7. Google AI Studio, Gemini API reference - <https://ai.google.dev/gemini-api/docs>
8. NIST SP 800-63B, digital identity guidelines (password storage) -
   <https://pages.nist.gov/800-63-3/sp800-63b.html>

---

## Appendix A - Running the project

```bash
python -m venv .venv
# Windows: .venv\Scripts\activate      macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
streamlit run app.py
```

Demo account: `demo_twin` / `DemoTwin#2026` (sample data, labelled as such in the UI).

## Appendix B - Screenshot checklist

See [`../screenshots/README.md`](../screenshots/README.md) for the ten required captures and the exact
file names expected by this report.
