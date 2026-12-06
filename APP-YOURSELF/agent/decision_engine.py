"""MODULE 6 :: weighted multi-criteria decision simulation.

Decision Score(option) =
      w1 * Preference alignment
    + w2 * Goal alignment
    + w3 * Risk compatibility
    + w4 * Priority alignment
    + w5 * Practicality

Each criterion is scored 0-100 from the user's stored profile, the weights are
normalised, and the option with the highest weighted mean wins. The weights are
learned (see ``agent/learning.py``) and the full contribution table is stored so
that every prediction can be audited afterwards.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any

import config
from agent.knowledge import (
    FACET_LABELS,
    PRIORITY_FACETS,
    content_tokens,
    detect_facets,
    facet_phrase,
)
from agent.perception import classify_scenario, normalize

CRITERIA: tuple[str, ...] = tuple(config.DEFAULT_CRITERION_WEIGHTS.keys())


def _clamp(value: float, low: float = 0.0, high: float = 100.0) -> float:
    return max(low, min(high, value))


@dataclass
class OptionEvaluation:
    label: str
    facets: dict[str, float]
    scores: dict[str, float | None]
    notes: dict[str, str]
    contributions: dict[str, float]
    total: float
    rank: int = 0
    imputed: list[str] = field(default_factory=list)

    def to_dict(self) -> dict:
        return {
            "label": self.label,
            "facets": self.facets,
            "scores": self.scores,
            "notes": self.notes,
            "contributions": self.contributions,
            "total": round(self.total, 1),
            "rank": self.rank,
            "imputed": self.imputed,
        }

    def top_drivers(self, count: int = 2) -> list[tuple[str, float]]:
        items = sorted(self.contributions.items(), key=lambda item: item[1], reverse=True)
        return items[:count]


# ---------------------------------------------------------------------------
# Criterion scorers
# ---------------------------------------------------------------------------
def _preference_alignment(facets: dict[str, float], pref: dict[str, float]) -> tuple[float | None, str]:
    if not facets:
        return None, "the wording carries no lifestyle signal"
    numerator = sum(strength * pref.get(facet, 0.5) for facet, strength in facets.items())
    denominator = sum(facets.values()) or 1.0
    score = 100 * numerator / denominator
    # Evidence breadth: a one-signal option cannot claim perfect alignment, because
    # a single detected facet is weak evidence of a good overall fit.
    breadth = min(1.0, 0.55 + 0.15 * len(facets))
    score *= breadth
    best = sorted(facets, key=lambda f: facets[f] * pref.get(f, 0.5), reverse=True)[:2]
    phrase = ", ".join(FACET_LABELS.get(f, f).lower() for f in best)
    note = f"reads as {facet_phrase(facets)} and lines up with your lean toward {phrase}"
    if len(facets) == 1:
        note += " (single signal, so alignment is discounted)"
    return round(_clamp(score), 1), note


def _goal_alignment(
    label: str, facets: dict[str, float], goal_vec: dict[str, float], goal_tokens: set[str]
) -> tuple[float | None, str]:
    if not goal_vec and not goal_tokens:
        return None, "no goals saved yet"
    score = 0.0
    if goal_vec:
        overlap = sum(strength * goal_vec.get(facet, 0.0) for facet, strength in facets.items())
        overlap /= max(sum(goal_vec.values()), 1e-6)
        score = 100 * min(1.0, overlap * 1.15)
    shared = sorted(content_tokens(label) & goal_tokens)
    if shared:
        score = min(100.0, score + 12 * len(shared))
    if shared:
        note = "shares " + ", ".join(f"'{word}'" for word in shared[:2]) + " with your saved goals"
    elif score >= 60:
        note = "points toward the themes behind your goals"
    else:
        note = "sits outside the goals you saved"
    return round(_clamp(score), 1), note


def _risk_compatibility(facets: dict[str, float], risk_target: float) -> tuple[float | None, str]:
    if not facets:
        return None, "risk level cannot be inferred from this option"
    upside = (
        0.50 * facets.get("adventure", 0)
        + 0.50 * facets.get("novelty", 0)
        + 0.35 * facets.get("spontaneity", 0)
        + 0.25 * facets.get("spending", 0)
        + 0.20 * facets.get("fun", 0)
    )
    downside = (
        0.55 * facets.get("security", 0)
        + 0.35 * facets.get("structure", 0)
        + 0.25 * facets.get("saving", 0)
        + 0.20 * facets.get("comfort", 0)
    )
    if upside == 0 and downside == 0:
        return None, "no explicit risk signal"
    option_risk = max(0.0, min(1.0, 0.5 + 0.55 * (upside - downside)))
    score = 100 - 100 * abs(option_risk - risk_target)
    direction = "more risk-forward" if option_risk > risk_target else "safer"
    return round(_clamp(score), 1), (
        f"{direction} than your {round(risk_target * 100)}/100 risk tolerance "
        f"(option risk index {round(option_risk * 100)})"
    )


def _priority_alignment(facets: dict[str, float], priorities: list[str]) -> tuple[float | None, str]:
    if not priorities:
        return None, "no ranked priorities saved"
    total_weight = 0.0
    covered = 0.0
    best_match = (None, 0.0)
    for rank, priority in enumerate(priorities):
        weight = max(0.5, 1.0 - 0.2 * rank)
        total_weight += weight
        mapping = PRIORITY_FACETS.get(priority, {})
        if not mapping:
            continue
        match = max((facets.get(facet, 0.0) * max(strength, 0.0) for facet, strength in mapping.items()), default=0.0)
        covered += weight * min(1.0, match * 1.2)
        if match > best_match[1]:
            best_match = (priority, match)
    if total_weight == 0:
        return None, "priorities could not be mapped"
    score = 100 * covered / total_weight
    note = (
        f"serves your #{priorities.index(best_match[0]) + 1} priority '{best_match[0]}'"
        if best_match[0] and best_match[1] > 0.15
        else "does not clearly serve a ranked priority"
    )
    return round(_clamp(score), 1), note


def _practicality(facets: dict[str, float]) -> tuple[float | None, str]:
    if not facets:
        return None, "effort cannot be inferred from this option"
    effort = facets.get("effort_high", 0.0) - facets.get("effort_low", 0.0)
    score = 100 * (
        0.68
        - 0.30 * max(0.0, effort)
        + 0.18 * max(0.0, -effort)
        + 0.12 * facets.get("structure", 0.0)
        + 0.08 * facets.get("security", 0.0)
    )
    if effort > 0.2:
        note = "demands sustained effort and time"
    elif effort < -0.2:
        note = "is a light lift that is easy to start"
    else:
        note = "is a moderate effort"
    return round(_clamp(score), 1), note


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------
def evaluate_option(label: str, kb, weights: dict[str, float], context: dict) -> OptionEvaluation:
    facets = detect_facets(label)
    scores: dict[str, float | None] = {}
    notes: dict[str, str] = {}

    scores["preference_alignment"], notes["preference_alignment"] = _preference_alignment(facets, context["pref"])
    scores["goal_alignment"], notes["goal_alignment"] = _goal_alignment(
        label, facets, context["goal_vec"], context["goal_tokens"]
    )
    scores["risk_compatibility"], notes["risk_compatibility"] = _risk_compatibility(facets, context["risk_target"])
    scores["priority_alignment"], notes["priority_alignment"] = _priority_alignment(facets, context["priorities"])
    scores["practicality"], notes["practicality"] = _practicality(facets)

    # Missing evidence is imputed as neutral (50) rather than dropped. Dropping it
    # would silently renormalise the weights and reward vaguely-worded options.
    imputed: list[str] = []
    for criterion in CRITERIA:
        if scores.get(criterion) is None:
            scores[criterion] = 50.0
            imputed.append(criterion)
            notes[criterion] = f"{notes.get(criterion, 'no signal')} - scored neutral (50)"

    weight_sum = sum(weights.get(criterion, 0.0) for criterion in CRITERIA) or 1.0
    total = sum(weights.get(criterion, 0.0) * float(scores[criterion]) for criterion in CRITERIA) / weight_sum
    contributions = {
        criterion: round(weights.get(criterion, 0.0) * float(scores[criterion]) / weight_sum, 1)
        for criterion in CRITERIA
    }

    return OptionEvaluation(
        label=label,
        facets=facets,
        scores=scores,
        notes=notes,
        contributions=contributions,
        total=round(_clamp(total), 1),
        imputed=imputed,
    )


def _build_context(kb) -> dict:
    return {
        "pref": kb.preference_vector(),
        "goal_vec": kb.goal_facet_vector(),
        "goal_tokens": kb.goal_tokens(),
        "priorities": list(kb.answers.get("priorities") or []),
        "risk_target": float(kb.scores.get("risk_tolerance", 50)) / 100 if kb.scores else 0.5,
    }


def _totals(evals: list[OptionEvaluation], weights: dict[str, float]) -> dict[str, float]:
    weight_sum = sum(weights.get(criterion, 0.0) for criterion in CRITERIA) or 1.0
    return {
        evaluation.label: round(
            sum(
                weights.get(criterion, 0.0) * float(evaluation.scores.get(criterion) or 50.0)
                for criterion in CRITERIA
            )
            / weight_sum,
            1,
        )
        for evaluation in evals
    }


def simulate(
    kb,
    scenario_text: str,
    options: list[str],
    scenario_type: str | None = None,
    urgency: float | None = None,
) -> dict:
    """Run the full evaluation and return a storable, explainable result dict."""
    labels: list[str] = []
    for option in options:
        clean = normalize(str(option))
        if clean and clean.lower() not in {label.lower() for label in labels}:
            labels.append(clean)
    if len(labels) < 2:
        raise ValueError("A decision needs at least two distinct options.")

    scenario_type = scenario_type or classify_scenario(scenario_text)
    resolved_urgency = 0.4 if urgency is None else max(0.0, min(1.0, float(urgency)))
    weights = kb.criterion_weights()
    context = _build_context(kb)

    evaluations = [evaluate_option(label, kb, weights, context) for label in labels]
    ranked = sorted(evaluations, key=lambda item: (-item.total, labels.index(item.label)))
    for position, evaluation in enumerate(ranked, start=1):
        evaluation.rank = position

    winner, runner_up = ranked[0], ranked[1]
    margin = round(winner.total - runner_up.total, 1)

    imputed_total = sum(len(evaluation.imputed) for evaluation in evaluations)
    coverage = 1.0 - imputed_total / (len(evaluations) * len(CRITERIA))
    completeness = float(kb.completeness or 0.0)
    confidence = _clamp(0.25 + 0.30 * completeness + 0.22 * coverage + 0.0015 * max(margin, 0), 0.2, 0.95)

    confidence_notes: list[str] = []
    if not kb.has_profile:
        confidence_notes.append("No saved profile: this is a generic, not personalised, evaluation.")
    elif completeness < 0.6:
        confidence_notes.append(
            f"Only {round(completeness * 100)}% of the profile signals are filled in, so alignment is estimated."
        )
    if margin < 5:
        confidence_notes.append("The top two options are within 5 points - treat this as a close call.")
    if coverage < 0.85:
        confidence_notes.append(
            "Some criteria had no usable signal for this scenario; those cells were scored as neutral (50) "
            "instead of being dropped, which lowers confidence."
        )
    if kb.feedback["total"]:
        confidence_notes.append(
            f"{kb.feedback['total']} feedback round(s) have already adjusted the criterion weights."
        )
    if not confidence_notes:
        confidence_notes.append("All criteria had usable evidence from your saved profile.")

    # Sensitivity: would a stronger focus on one criterion flip the winner?
    sensitivity: list[str] = []
    for criterion in CRITERIA:
        variant = dict(weights)
        variant[criterion] = weights[criterion] * 1.8
        total = sum(variant.values()) or 1.0
        variant = {key: value / total for key, value in variant.items()}
        totals = _totals(evaluations, variant)
        best = max(totals, key=lambda label: totals[label])
        if best != winner.label and len(sensitivity) < 2:
            sensitivity.append(
                f"If '{config.CRITERION_LABELS[criterion]}' mattered ~80% more, '{best}' would win instead."
            )

    dominant_criterion = max(weights, key=lambda key: weights[key])
    reasoning_steps = [
        {
            "stage": "Perception",
            "title": "Scenario understood",
            "detail": (
                f"Classified as {scenario_type}; {len(labels)} options detected; "
                f"urgency {round(resolved_urgency * 100)}%."
            ),
        },
        {
            "stage": "Knowledge",
            "title": "Profile retrieved",
            "detail": (
                f"{len(kb.scores)} personality dimensions, {len(context['priorities'])} priorities, "
                f"{len(kb.goals)} goals and a {round(completeness * 100)}% complete profile."
            ),
        },
        {
            "stage": "Reasoning",
            "title": "Criteria weighted",
            "detail": "Weights: "
            + ", ".join(
                f"{config.CRITERION_LABELS[key]} {round(value * 100)}%" for key, value in weights.items()
            ),
        },
        {
            "stage": "Decision",
            "title": "Options scored",
            "detail": "; ".join(
                f"{evaluation.label} {evaluation.total}/100" for evaluation in ranked
            ),
        },
        {
            "stage": "Explanation",
            "title": "Why the winner wins",
            "detail": (
                f"{winner.label} leads by {margin} point(s), mostly through "
                + ", ".join(
                    f"{config.CRITERION_LABELS[c].lower()} ({points} pts)"
                    for c, points in winner.top_drivers(2)
                )
                + f". '{config.CRITERION_LABELS[dominant_criterion]}' carries the largest weight "
                f"({round(weights[dominant_criterion] * 100)}%)."
            ),
        },
        {
            "stage": "Learning",
            "title": "Feedback loop open",
            "detail": "Your verdict on this prediction will adjust the criterion weights for next time.",
        },
    ]

    top_driver_text = ", ".join(
        config.CRITERION_LABELS[c].lower() for c, _ in winner.top_drivers(2)
    )
    summary = (
        f"Predicted choice: {winner.label} ({winner.total}/100, {margin:+.1f} vs {runner_up.label}). "
        f"Driven mainly by {top_driver_text}; confidence {round(confidence * 100)}%."
    )

    result = {
        "scenario_text": scenario_text,
        "scenario_type": scenario_type,
        "urgency": round(resolved_urgency, 2),
        "weights": weights,
        "options": [evaluation.to_dict() for evaluation in ranked],
        "winner": winner.label,
        "winner_score": winner.total,
        "runner_up": runner_up.label,
        "runner_up_score": runner_up.total,
        "margin": margin,
        "confidence": round(confidence, 3),
        "confidence_pct": round(confidence * 100),
        "confidence_notes": confidence_notes,
        "sensitivity": sensitivity,
        "reasoning_steps": reasoning_steps,
        "summary": summary,
        "dominant_criterion": dominant_criterion,
        "generated_at": datetime.now(timezone.utc).replace(microsecond=0).isoformat(),
        "profile_completeness": round(completeness, 3),
        "feedback_rounds": kb.feedback["total"],
    }
    return result


def option_payload(options: list[str]) -> list[dict]:
    """Facets are stored with the scenario so history stays reproducible."""
    payload = []
    for option in options:
        label = normalize(str(option))
        if label:
            payload.append({"label": label, "facets": detect_facets(label)})
    return payload
