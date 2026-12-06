# Test report - APP YOURSELF

**Executed:** 6 December 2026
**Command:** `pytest -q`
**Result:** `53 passed in 61.41s` (0 failed, 0 skipped, 0 errors)

## 1. Environment

| Item | Value |
|---|---|
| OS | Windows (win32) |
| Python | 3.13.5 |
| Streamlit | 1.68.0 |
| Plotly | 6.9.0 |
| pandas | 2.3.3 |
| SQLite | bundled with Python 3.13 |
| Database per test | isolated temporary file, schema re-created per test |

Each test runs against its own SQLite file (`tmp_path/appyourself_test.db`), so tests are independent
and never touch the application's real `data/appyourself.db`.

## 2. What is covered

### `tests/test_authentication_and_db.py` (10 tests)

| Test | Verifies |
|---|---|
| `test_password_hash_is_salted_and_verifiable` | Two hashes of the same password differ (salt), plaintext absent, correct/incorrect/garbage verification |
| `test_duplicate_registration_is_rejected` | Unique username and unique email (case-insensitive) |
| `test_registration_validation_rules` | Username length/charset, email format, password length, confirmation match |
| `test_login_success_and_failure` | Login by username and by email; wrong password and unknown user return `None` |
| `test_password_change` | Wrong current password refused; successful change; new password authenticates |
| `test_profile_is_persisted` | Profile JSON round-trip from SQLite |
| `test_profile_update_replaces_answers` | Editing updates the same row (`UNIQUE user_id`), not a duplicate |
| `test_data_survives_a_new_connection` | Data readable after re-pointing the DB layer at the file |
| `test_cascade_delete_removes_everything` | All 10 tables empty after `delete_user` |
| `test_export_contains_everything_but_never_the_password` | Export contains profile/account data and **no** `password_hash` |

### `tests/test_agent.py` (23 tests)

| Area | Tests |
|---|---|
| Perception | option extraction (inline `or`, `between … and`, labelled options), intent classification, scenario classification, facet detection |
| Personality analysis | all eight dimensions in 0-100, contribution points sum to the dimension score, weights sum to 1, profile extremes move the right dimensions, completeness |
| Retrieval | relevant preferences ranked by relevance, preference vector responds to the profile (planner prefers structure, cautious prefers security) |
| Decision engine | profile-aligned option wins, totals sorted, confidence bounded, weights normalised to 1, fewer than two options raises `ValueError` |
| Explanation | all five reasoning stages present, summary + confidence notes + per-option notes/contributions, narrative contains the winner |
| Persistence | decision saved and read back, history ordered |
| Twin / chat | answer grounded in profile facts, simulated decision persisted with a `decision_id`, no invented identity when the profile is missing, chat history persistence and clearing |
| Learning | feedback changes weights and normalises, requires a valid actual choice, correct feedback reinforces, facet signals learned, learning curve reconstructable |
| Recommendations | evidence on every recommendation, no duplicates of stored goals, daily focus uses goals + priorities |
| Lifecycle | all six example scenarios simulate with a winner among the supplied options |

### `tests/test_daily_plan.py` (9 tests)

| Test | Verifies |
|---|---|
| `test_plan_is_generated_and_idempotent` | One plan per day, 1-5 items, second call returns the same item ids |
| `test_plan_uses_goals_and_top_priority` | Goal-linked items exist, `goal_id` is set, the top priority is protected |
| `test_plan_items_are_unique` | No duplicate titles in one plan |
| `test_toggling_updates_goal_progress_both_ways` | Checking off adds 5 points to the linked goal; un-checking restores the original value |
| `test_completion_and_streak` | Full completion gives 100% and a 1-day streak; re-opening an item drops the streak |
| `test_custom_items_and_removal` | Custom item added as `kind=custom` and removable |
| `test_yesterday_carries_over_and_regeneration_keeps_done_work` | Unfinished items carry over; regeneration keeps completed items and respects the 5-item cap |
| `test_briefing_is_plain_speakable_text` | Briefing contains the name, item count, no markdown, suitable for speech synthesis |
| `test_plan_is_removed_with_the_account` | Cascade delete removes plans and plan items |

### `tests/test_pages.py` (11 tests)

Each of the ten pages is executed **headlessly** with Streamlit's `AppTest` runner against a seeded
account (profile, personality, goals, one chat turn, one saved decision), plus the logged-out landing
page. The assertion is that the page runs with **zero exceptions** and renders content — this catches
import errors, widget/session-state misuse, chart API errors and template mistakes.

Pages covered: dashboard, daily plan, identity builder, personality, digital twin, twin chat,
decision simulator, goal advisor, analytics, settings (plus `app.py` auth screen).

## 3. Defects found by testing and fixed

| # | Defect | Fix |
|---|---|---|
| 1 | Decision explanation crashed: `_decision_text` and `decision_narrative` called `top_drivers()` on the stored **dict** instead of the dataclass | Extracted a `_driver_items(option: dict)` helper used by both |
| 2 | "What are my strongest qualities?" fell through to the generic reflection handler because the lexicon only matched "best qualities" | Added `strongest` and `qualit(y|ies)` intent patterns; verified grounding now lists real dimensions |
| 3 | `revise` was not a study keyword, so "revise for my exam" classified as a social scenario | Added `revise` to the study scenario lexicon |
| 4 | Vaguely worded options could win by *skipping* criteria (missing scores were dropped and the remaining weights renormalised) | Missing criteria are now imputed as neutral 50 and flagged; evidence-breadth discount stops one-keyword options claiming perfect alignment |
| 5 | Feedback learning was mathematically correct but invisible: signals were derived from weighted contributions, so one verdict moved a weight by ~0.1 points | Learning signals now use the raw 0-100 criterion scores (learning rates 0.06 / 0.10 / 0.18); one "different choice" verdict moves the relevant weights by ~2 points and is visible in the analytics learning curve |
| 6 | Daily plan regeneration could exceed the five-item cap, because completed items are kept while a full set of new items was appended | Regeneration now spends only the remaining budget (`MAX_ITEMS - current_items`) |
| 7 | While logged out, the sidebar listed every page (lowercase filenames) and clicking one ran the page script directly, bypassing the login gate and rendering a blank page - Streamlit auto-discovers a folder named `pages/` and does this before `st.navigation` runs | Page modules moved to `views/`; only `st.navigation` serves them, after authentication |

## 4. Re-running the suite

```bash
# from the project root, with the virtual environment active
pytest -q

# verbose, one file at a time
pytest -q tests/test_agent.py -v

# a single behaviour
pytest -q "tests/test_agent.py::test_decision_prefers_the_profile_aligned_option"
```

## 5. Manual test script (for the viva)

| Step | Action | Expected result |
|---|---|---|
| 1 | Open the app logged out | Landing page with logo, tagline, auth card, agent-cycle strip |
| 2 | Register `viva_user` / `viva@example.com` / `VivaPass123` | Account created, redirected to dashboard, onboarding message |
| 3 | Try registering the same username | "That username is already taken." |
| 4 | Try a password under 8 characters | Validation error, no account created |
| 5 | Log out, log in with the wrong password | "Those credentials do not match an account." |
| 6 | Log in correctly | Dashboard shows profile-not-built state |
| 7 | Identity Builder: save with a 1-character name | Validation error, nothing saved |
| 8 | Fill the questionnaire properly and save | Success message; archetype appears in the sidebar |
| 9 | Personality Analysis | Radar + bar chart; expand "How each score was computed" and confirm points sum to each dimension |
| 10 | Twin Chat: ask "What are my strongest qualities?" | Answer lists dimensions with scores; "Why this answer" shows the retrieved facts |
| 11 | Twin Chat: ask "Should I attend a party or stay home and revise?" | Prediction with scores, margin, confidence, caveat; visible in history |
| 12 | Decision Simulator: load an example, run it | Winner card, comparison chart, criterion matrix, explanation |
| 13 | Submit "I would choose something else" + actual choice | Weight before/after table + success message |
| 14 | Analytics | Agreement rate and learning curve now visible; weights changed |
| 15 | Settings → export | JSON download containing profile, goals, decisions, feedback, chat |
| 16 | Restart the app (Ctrl+C, `streamlit run app.py`) and log in | Profile, chat, decisions and learned weights are all still there |
| 17 | Settings → reset twin | Personality measurement and weights cleared; profile and goals kept |
| 18 | Daily Plan: check one item off | Checkbox stays checked after reload; linked goal progress rises by 5 in Goal Advisor |
| 19 | Daily Plan: press *Speak my briefing* (Chrome/Edge) | The briefing is read aloud; the button switches to Stop while speaking |
| 20 | Twin Chat: open *Ask by voice*, allow the microphone and speak a question | Transcript appears and is sent as the next message (typed fallback still works) |
| 21 | Settings → delete account (type DELETE) | Logged out; all tables empty for that user |

## 6. Not covered / limitations

- No real browser end-to-end driver (Playwright/Selenium) was run; pages are verified by Streamlit's
  headless `AppTest` runner, which executes the same script and widget tree but does not paint pixels.
  Visual review is a manual step (see `screenshots/README.md`).
- The optional Gemini layer is not exercised against the live API (no key in the test environment).
  The fallback path *is* exercised: chat tests run with no key and must still produce grounded answers.
- **Voice interaction was not exercised in a browser** during this test run: the component renders and
the pages execute, but microphone permission, recognition accuracy and audio output are manual checks
(Chrome/Edge). TTS/STT availability is browser-dependent by design.
- No load/performance testing; the app is designed for single-user local demonstration.
- SQLite behaves as a single-file store; concurrent multi-process writes are not tested.
