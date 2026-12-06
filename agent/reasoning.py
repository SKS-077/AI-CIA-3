"""REASONING + ACTION stages of the agent cycle.

The reasoning engine composes an answer *only* from stored profile facts. It
handles each detected intent with a different template, always exposing the
inputs it used so the UI can show a "Why this answer" trace.

There are no invented personal memories here: if a fact is not in the profile,
the twin says what it does not know.
"""

from __future__ import annotations

from dataclasses import dataclass, field

import config
from agent import personality_analyzer as pa
from agent import recommendation as rec
from agent.decision_engine import simulate
from agent.knowledge import PRIORITY_FACETS, facet_phrase
from agent.perception import Percept


@dataclass
class AgentResponse:
    text: str
    intent: str
    reasoning: list[dict] = field(default_factory=list)
    grounding: list[str] = field(default_factory=list)
    used_decision: dict | None = None
    decision_id: int | None = None

    def to_meta(self) -> dict:
        return {
            "intent": self.intent,
            "reasoning": self.reasoning,
            "grounding": self.grounding,
            "decision_id": self.decision_id,
        }


# ---------------------------------------------------------------------------
# Formatting helpers
# ---------------------------------------------------------------------------
def _bullets(items: list[str], marker: str = "-") -> str:
    return "\n".join(f"{marker} {item}" for item in items)


def _opener(kb) -> str:
    style = kb.communication_style
    if style == "Warm & supportive":
        return f"Here is what your profile points to, {kb.display_name} - honestly, and without judgement.\n\n"
    if style == "Playful & casual":
        return "Twin mode on. Let's read the data you saved.\n\n"
    if style == "Analytical & detailed":
        return "Short answer first, then the reasoning trail.\n\n"
    return ""


def _band(value: float) -> str:
    return "high" if value >= 65 else ("low" if value <= 35 else "balanced")


def _dimension_sentence(key: str, value: float) -> str:
    dim = next((item for item in pa.DIMENSIONS if item["key"] == key), None)
    if not dim:
        return f"{key}: {round(value)}/100"
    band = _band(value)
    pole = dim["high"] if band == "high" else (dim["low"] if band == "low" else "balanced")
    return (
        f"**{dim['label']} {round(value)}/100** - you sit on the {pole.lower()} side "
        f"({dim['low'].lower()} to {dim['high'].lower()}). {dim['blurb']}"
    )


def _step(stage: str, title: str, detail: str) -> dict:
    return {"stage": stage, "title": title, "detail": detail}


def _no_profile(kb, percept: Percept) -> AgentResponse:
    return AgentResponse(
        text=(
            "I do not have a profile to reason from yet, so I will not invent one.\n\n"
            "Open **AI Identity Builder** in the sidebar and save your questionnaire. "
            "Once it exists I can answer from your personality dimensions, priorities and goals - "
            "and every decision I simulate will be traceable back to those saved answers."
        ),
        intent=percept.intent,
        reasoning=[
            _step("Perception", "Intent recognised", f"Detected a '{percept.intent}' request."),
            _step("Knowledge", "Profile missing", "No questionnaire answers were found for this account."),
            _step("Action", "Guided onboarding", "Asked for profile data instead of fabricating an identity."),
        ],
        grounding=["No profile data available"],
    )


# ---------------------------------------------------------------------------
# Intent handlers
# ---------------------------------------------------------------------------
def _handle_identity(kb, percept: Percept) -> AgentResponse:
    dimensions = ", ".join(
        f"{dim['label'].lower()} {round(kb.scores[dim['key']])}" for dim in pa.DIMENSIONS if dim["key"] in kb.scores
    )
    text = _opener(kb) + (
        f"I'm your digital twin - an AI representation built from the {len(kb.scores)} personality dimensions "
        f"and {kb.analysis.get('answered', 0)} profile answers you saved. I have no memories of my own, so I never "
        "claim experiences; I reason over stored facts.\n\n"
        f"**How I read you:** {kb.archetype}. "
        f"{kb.analysis.get('summary', '')}\n\n"
        f"**Dimensions in play:** {dimensions or 'not measured yet'}.\n\n"
        f"**What I can do:** simulate a choice with a weighted decision model, explain every score, "
        f"recommend goals from your saved priorities, and adjust my weights when you tell me I was wrong.\n\n"
        f"{config.SIMULATION_DISCLAIMER}"
    )
    return AgentResponse(
        text=text,
        intent=percept.intent,
        reasoning=[
            _step("Perception", "Identity question", "The user asked what the twin is."),
            _step("Knowledge", "Profile loaded", f"Archetype '{kb.archetype}' from {len(kb.scores)} dimensions."),
            _step("Action", "Transparency answer", "Described capabilities and the simulation boundary."),
        ],
        grounding=kb.profile_facts(limit=6),
    )


def _handle_strengths(kb, percept: Percept) -> AgentResponse:
    ranked = sorted(kb.scores.items(), key=lambda item: item[1], reverse=True)
    lines = [_dimension_sentence(key, value) for key, value in ranked[:3]]
    watchouts = kb.analysis.get("watchouts") or []
    stated = (kb.answers.get("strengths") or "").strip()
    improvement = (kb.answers.get("improvement_areas") or "").strip()

    text = _opener(kb) + "**Your strongest signals, ranked from your own answers**\n\n"
    text += _bullets(lines) + "\n\n"
    if stated:
        text += f"**In your words:** \"{stated}\"\n\n"
    if watchouts:
        text += "**Where the same profile can work against you**\n\n" + _bullets(watchouts) + "\n\n"
    if improvement:
        text += f"**The growth area you named:** \"{improvement}\" - the Goal Advisor turns that into a weekly action.\n\n"
    text += (
        "These are self-report scores, not a verdict about your ability. They are strongest when you use them to "
        "choose environments, not to label yourself."
    )

    return AgentResponse(
        text=text,
        intent=percept.intent,
        reasoning=[
            _step("Perception", "Strengths request", "Asked for a qualities summary."),
            _step(
                "Knowledge",
                "Dimensions retrieved",
                "Top three dimensions: " + ", ".join(f"{pa.DIMENSION_LABELS[k]} {round(v)}" for k, v in ranked[:3]),
            ),
            _step("Reasoning", "Interpretation", "Mapped high and low poles to strengths and watch-outs."),
            _step("Action", "Answer composed", f"Styled for {kb.communication_style}."),
        ],
        grounding=kb.profile_facts(limit=8),
    )


def _handle_approach(kb, percept: Percept) -> AgentResponse:
    style = kb.answers.get("decision_style") or "Analyse every option"
    planning = float(kb.scores.get("planning", 50))
    risk = float(kb.scores.get("risk_tolerance", 50))
    decisiveness = float(kb.scores.get("decisiveness", 50))

    if style == "Analyse every option":
        steps = [
            "Write the real options down - vague choices produce vague decisions.",
            "Score each option against the four things you value most in your profile.",
            f"Check the downside against your risk tolerance ({round(risk)}/100) rather than your mood.",
            f"Set a decision deadline; your decisiveness sits at {round(decisiveness)}/100, so time-box the analysis.",
        ]
    elif style == "Trust my gut":
        steps = [
            "Name your first instinct in one sentence.",
            "Test it against three stored facts: priority, goal and risk tolerance.",
            f"Because your planning score is {round(planning)}/100, add one written check for what could go wrong.",
            "Commit once those three checks pass; more analysis will not change the answer.",
        ]
    elif style == "Ask people I trust":
        steps = [
            "Choose two people who know different sides of you.",
            "Ask them the same question, without describing your preferred answer.",
            "Compare their reasoning with your own priorities and goals.",
            "Decide privately with a deadline, so the decision stays yours.",
        ]
    else:
        steps = [
            "Shrink the decision to the smallest reversible next step.",
            f"Give it a 24-hour window; your decisiveness score is {round(decisiveness)}/100.",
            "Use your top priority as the tie-breaker.",
            "Review the outcome in a week and record feedback so the twin learns.",
        ]

    priorities = kb.answers.get("priorities") or []
    text = _opener(kb) + (
        f"Your stored decision style is **{style}**, so this is the order of operations I would follow if I were you:\n\n"
        + _bullets([f"{index}. {item}" for index, item in enumerate(steps, start=1)], marker="")
        + "\n\n"
    )
    if priorities:
        text += (
            f"Your tie-breaker is **{priorities[0]}** - the first ranked of your {len(priorities)} priorities. "
            "If two options look equal, the one that protects that priority wins.\n\n"
        )
    text += (
        "When you give me two concrete options, I can run the weighted model and show the exact numbers "
        "behind the recommendation in **Decision Simulator**."
    )

    return AgentResponse(
        text=text,
        intent=percept.intent,
        reasoning=[
            _step("Perception", "Approach question", f"Facets detected: {percept.facet_phrase}."),
            _step("Knowledge", "Decision style retrieved", f"Stored style: {style}."),
            _step(
                "Reasoning",
                "Procedure derived",
                f"Tailored {len(steps)} steps to decision style, planning {round(planning)} and risk {round(risk)}.",
            ),
            _step("Action", "Answer composed", "No decision was simulated because no options were named."),
        ],
        grounding=kb.profile_facts(limit=6),
    )


def _handle_environment(kb, percept: Percept) -> AgentResponse:
    env = kb.answers.get("work_environment") or "not specified"
    study = kb.answers.get("study_habit") or "not specified"
    extra = float(kb.scores.get("extraversion", 50))
    collab = float(kb.scores.get("collaboration", 50))
    text = _opener(kb) + (
        f"You saved **{env}** as your preferred environment, and **{study}** as your study rhythm.\n\n"
        f"{_dimension_sentence('collaboration', collab)}\n\n"
        f"{_dimension_sentence('extraversion', extra)}\n\n"
        "**What that means in practice**\n"
        + _bullets([
            (
                "Choose rooms where your best work is the default, not the exception."
                if collab >= 55
                else "Protect uninterrupted blocks; shared space will cost you more than it gives."
            ),
            (
                "Put collaboration on the calendar rather than hoping it happens."
                if collab < 55
                else "Keep one solo block a day so collaboration does not eat your deep work."
            ),
            (
                "Use ambient noise to your advantage; total silence is not automatically better."
                if env == "Busy cafe or co-working"
                else "Use a consistent location cue so focus starts faster."
            ),
        ])
        + "\n\n"
        + "Environment is one of the few things you can change today, which makes it a high-leverage lever."
    )
    return AgentResponse(
        text=text,
        intent=percept.intent,
        reasoning=[
            _step("Perception", "Environment question", "Asked about preferred working conditions."),
            _step("Knowledge", "Environment retrieved", f"{env}; study habit {study}."),
            _step("Reasoning", "Fit analysis", "Combined environment, collaboration and extraversion scores."),
            _step("Action", "Practical guidance", "Converted scores into three environment changes."),
        ],
        grounding=kb.profile_facts(limit=6),
    )


def _handle_motivation(kb, percept: Percept) -> AgentResponse:
    motivation = kb.answers.get("motivation") or "not specified"
    priorities = kb.answers.get("priorities") or []
    goals = [goal for goal in kb.goals if goal["status"] == "active"]
    text = _opener(kb) + (
        f"Your stored core motivation is **{motivation}**, and your highest-ranked priority is "
        f"**{priorities[0] if priorities else 'not set'}**.\n\n"
    )
    if goals:
        text += "**What you have already committed to**\n" + _bullets(
            [f"{goal['title']} ({goal['progress']}% complete)" for goal in goals[:4]]
        ) + "\n\n"
    else:
        text += (
            "You have not stored any goals yet, so motivation is currently a trait description "
            "rather than something with a target. The Goal Advisor can convert it into one.\n\n"
        )
    text += (
        f"**How to use that today:** pick the task that serves *{priorities[0] if priorities else motivation}* "
        "and make it the first block of your day. Motivation follows evidence of progress more reliably than the "
        "other way round."
        if priorities
        else "**How to use that today:** name one task that genuinely serves your motivation, then schedule it before anything reactive."
    )
    return AgentResponse(
        text=text,
        intent=percept.intent,
        reasoning=[
            _step("Perception", "Motivation question", "Asked what drives them."),
            _step("Knowledge", "Motivation + goals retrieved", f"{motivation}; {len(goals)} active goals."),
            _step("Reasoning", "Linked trait to commitments", "Connected the driver to ranked priorities."),
            _step("Action", "Advice composed", "One concrete action grounded in stored data."),
        ],
        grounding=kb.profile_facts(limit=6),
    )


def _handle_priority_today(kb, percept: Percept) -> AgentResponse:
    focus = rec.daily_focus(kb, limit=3)
    text = _opener(kb) + "**If today were mine, I would spend it on these three things**\n\n" + _bullets(
        [f"**{index}. {item['title']}** - {item['why']}" for index, item in enumerate(focus, start=1)], marker=""
    ) + "\n\n"
    text += (
        "The order comes from your least advanced active goal, your top-ranked priority, then your strongest "
        "profile signal. Re-rank it if today has a hard deadline the profile cannot see."
    )
    return AgentResponse(
        text=text,
        intent=percept.intent,
        reasoning=[
            _step("Perception", "Prioritisation request", "Asked what to focus on now."),
            _step("Knowledge", "Goals + priorities loaded", f"{len(kb.goals)} goals, {len(kb.answers.get('priorities') or [])} priorities."),
            _step("Reasoning", "Focus ranked", "Least advanced goals first, then top priority, then advisor rules."),
            _step("Action", "Three-item plan", "Presented with the reason for each item."),
        ],
        grounding=kb.profile_facts(limit=6),
    )


def _handle_goals(kb, percept: Percept) -> AgentResponse:
    snapshot = rec.goal_snapshot(kb)
    text = _opener(kb) + (
        f"You have **{snapshot['active']} active goal(s)** and **{snapshot['done']} completed**. "
        + (
            f"Average progress across active goals is **{snapshot['average_progress']}%**.\n\n"
            if snapshot["average_progress"] is not None
            else "No active goal has progress recorded yet.\n\n"
        )
    )
    if snapshot["goals"]:
        text += "**Stored goals**\n" + _bullets(
            [
                f"{goal['title']} - {goal['progress']}% ({goal['status']})"
                for goal in snapshot["goals"][:6]
            ]
        ) + "\n\n"
    suggestions = rec.recommend_goals(kb, limit=2)
    if suggestions:
        text += "**Next best additions from your profile**\n" + _bullets(
            [f"{item['title']} - {item['evidence']}" for item in suggestions]
        ) + "\n\n"
    text += "Open **Goal Advisor** to accept these, update progress or add your own."
    return AgentResponse(
        text=text,
        intent=percept.intent,
        reasoning=[
            _step("Perception", "Goal question", "Asked about ambitions or progress."),
            _step("Knowledge", "Goal table read", f"{snapshot['active']} active, {snapshot['done']} done."),
            _step("Recommendation", "Advisor rules fired", f"{len(suggestions)} suggestions matched the profile."),
            _step("Action", "Summary composed", "Goals and suggestions presented together."),
        ],
        grounding=kb.profile_facts(limit=6),
    )


def _driver_items(option: dict, count: int = 3) -> list[tuple[str, float]]:
    """Top contributions of a stored option dict (best first)."""
    contributions = option.get("contributions") or {}
    return sorted(contributions.items(), key=lambda item: item[1], reverse=True)[:count]


def _decision_text(result: dict, kb) -> str:
    winner = result["options"][0]
    runner = result["options"][1]
    driver_lines = []
    for criterion, points in _driver_items(winner, 3):
        label = config.CRITERION_LABELS.get(criterion, criterion)
        note = winner["notes"].get(criterion, "")
        driver_lines.append(f"**{label}** contributed {points} pts - {note}.")
    spread = " - a close call" if result["margin"] < 5 else ""
    text = _opener(kb) + (
        f"**If I were you, I would lean toward: {result['winner']}**\n\n"
        f"Score **{winner['total']}/100**, {abs(result['margin']):.1f} point(s) ahead of "
        f"'{result['runner_up']}' ({runner['total']}/100){spread}. "
        f"Confidence in this simulation: **{result['confidence_pct']}%**.\n\n"
        f"**Why it wins**\n" + _bullets(driver_lines) + "\n\n"
    )
    top_keys = {criterion for criterion, _ in _driver_items(winner, 3)}
    other_notes = [
        f"{config.CRITERION_LABELS.get(c, c)}: {winner['notes'].get(c, '')}"
        for c in winner["scores"]
        if c not in top_keys and winner["scores"].get(c) is not None
    ]
    if other_notes:
        text += "**What else I checked**\n" + _bullets(other_notes) + "\n\n"
    text += "**Confidence caveats**\n" + _bullets(result["confidence_notes"]) + "\n\n"
    if result["sensitivity"]:
        text += "**What would change the answer**\n" + _bullets(result["sensitivity"]) + "\n\n"
    text += (
        "Tell me what you would actually choose in **Decision Simulator** and I will re-weight the model. "
        f"{config.SIMULATION_DISCLAIMER}"
    )
    return text


def _handle_decision(kb, percept: Percept) -> AgentResponse:
    if len(percept.options) < 2:
        fallback = _handle_approach(kb, percept)
        fallback.text = (
            "I can simulate that, but I need at least two concrete options so the comparison is real - "
            "I will not invent choices on your behalf.\n\n"
            "Try: *\"Should I take the internship in another city or stay at my current job?\"* "
            "You can also paste the options directly in **Decision Simulator**.\n\n"
            + fallback.text
        )
        return fallback

    result = simulate(
        kb,
        percept.normalized,
        percept.options,
        scenario_type=percept.scenario_type,
        urgency=percept.urgency,
    )
    payload = {
        "scenario_text": percept.normalized,
        "scenario_type": percept.scenario_type,
        "urgency": percept.urgency,
        "options": [{"label": option["label"], "facets": option["facets"]} for option in result["options"]],
        "result": result,
    }
    return AgentResponse(
        text=_decision_text(result, kb),
        intent="decision",
        reasoning=result["reasoning_steps"],
        grounding=kb.profile_facts(limit=8),
        used_decision=payload,
    )


def _handle_reflection(kb, percept: Percept) -> AgentResponse:
    preferences = kb.retrieve_preferences(percept.normalized, limit=3)
    text = _opener(kb)
    if preferences:
        text += "**Relevant parts of your saved profile**\n" + _bullets(
            [f"**{item.label}:** {item.value}" for item in preferences]
        ) + "\n\n"
    text += (
        f"Reasoning as your twin: the question touches **{percept.facet_phrase}**. "
        "I would answer it by putting your top priority first, then checking whether the option fits the risk "
        "level you tolerate, then asking whether it moves a saved goal forward.\n\n"
        "If you want a numeric answer rather than a framework, paste two options and I will run the "
        "weighted model. If you want it to be sharper, fill in the parts of your profile that are still empty - "
        f"it is currently **{round(kb.completeness * 100)}% complete**."
    )
    return AgentResponse(
        text=text,
        intent=percept.intent,
        reasoning=[
            _step("Perception", "Open question", f"Facets detected: {percept.facet_phrase}."),
            _step(
                "Knowledge",
                "Preferences retrieved",
                f"{len(preferences)} relevant attributes ranked by keyword relevance.",
            ),
            _step("Reasoning", "Framework applied", "Priority, then risk, then goal alignment."),
            _step("Action", "Reflective answer", "Offered a simulation path when options are supplied."),
        ],
        grounding=kb.profile_facts(limit=6),
    )


def _handle_smalltalk(kb, percept: Percept) -> AgentResponse:
    return AgentResponse(
        text=(
            f"Hey {kb.display_name}. I'm running on your saved profile ({round(kb.completeness * 100)}% complete).\n\n"
            "You can ask me what you would probably choose, what your strongest qualities are, how you would "
            "approach a hard decision, what to prioritise today, or what motivates you. Give me two options and "
            "I will score them with your own weights."
        ),
        intent=percept.intent,
        reasoning=[_step("Perception", "Greeting", "Small talk detected.")],
        grounding=kb.profile_facts(limit=3),
    )


HANDLERS = {
    "identity": _handle_identity,
    "strengths": _handle_strengths,
    "environment": _handle_environment,
    "motivation": _handle_motivation,
    "goals": _handle_goals,
    "priority_today": _handle_priority_today,
    "approach": _handle_approach,
    "decision": _handle_decision,
    "smalltalk": _handle_smalltalk,
    "reflection": _handle_reflection,
}


def answer_question(percept: Percept, kb) -> AgentResponse:
    """Dispatch a percept to the matching reasoning handler."""
    if not kb.has_profile or not kb.has_scores:
        return _no_profile(kb, percept)
    handler = HANDLERS.get(percept.intent, _handle_reflection)
    response = handler(kb, percept)
    response.intent = percept.intent
    return response


# ---------------------------------------------------------------------------
# Narrative used by the Decision Simulator page
# ---------------------------------------------------------------------------
def decision_narrative(result: dict, kb) -> str:
    winner = result["options"][0]
    runner = result["options"][1]
    lines = [
        f"**{kb.display_name}'s twin would lean toward: {winner['label']}**",
        "",
        f"Score **{winner['total']}/100** versus **{runner['total']}/100** for '{runner['label']}' "
        f"({abs(result['margin']):.1f} point gap). Confidence: **{result['confidence_pct']}%**.",
        "",
        "**Why**",
    ]
    for criterion, points in _driver_items(winner, 3):
        lines.append(
            f"- **{config.CRITERION_LABELS.get(criterion, criterion)}** - {points} pts. "
            f"{winner['notes'].get(criterion, '')}"
        )
    lines.extend(["", "**Weights used**"])
    lines.append(
        "- "
        + ", ".join(
            f"{config.CRITERION_LABELS[key]} {round(value * 100)}%" for key, value in result["weights"].items()
        )
        + (" (adapted from your feedback)" if result.get("feedback_rounds") else " (default weights)")
    )
    lines.extend(["", "**Confidence notes**"])
    lines.extend(f"- {note}" for note in result["confidence_notes"])
    if result["sensitivity"]:
        lines.extend(["", "**What would flip the result**"])
        lines.extend(f"- {item}" for item in result["sensitivity"])
    lines.extend(["", f"_{config.SIMULATION_DISCLAIMER}_"])
    return "\n".join(lines)


def facet_breakdown(result: dict) -> list[dict]:
    """Flat rows for the transparent per-criterion table."""
    rows: list[dict] = []
    for option in result["options"]:
        row = {"Option": option["label"]}
        for criterion in config.DEFAULT_CRITERION_WEIGHTS:
            value = option["scores"].get(criterion)
            row[config.CRITERION_LABELS[criterion]] = (
                round(value) if value is not None else None
            )
        row["Weighted score"] = round(option["total"], 1)
        rows.append(row)
    return rows


def priority_hint(kb) -> str:
    priorities = kb.answers.get("priorities") or []
    if not priorities:
        return "Add ranked priorities in the Identity Builder to make priority alignment meaningful."
    top = priorities[0]
    facets = ", ".join(sorted(PRIORITY_FACETS.get(top, {})))
    return f"Your top priority '{top}' maps to the facets: {facets or 'none mapped'}."
