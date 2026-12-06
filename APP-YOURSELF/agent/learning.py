"""MODULE 7 :: adaptive learning from user feedback.

The learning rule is deliberately small and auditable:

    w_c' = clamp( w_c * exp( lr * signal_c ), MIN, MAX )   then normalised

`signal_c` is how much criterion *c* scored the option the user actually
prefers relative to the option the twin predicted (or, for a correct
prediction, relative to the average option). It is computed from the raw 0-100
criterion scores, not from the weighted contributions, so the nudge is not
self-reinforcing. Positive signals raise a criterion's weight, negative signals
lower it.

A second, slower channel learns facet preferences (for example "this user
chooses social options more often than the profile suggested") with an
exponential moving average. Both are stored in SQLite, so the learning survives
a restart and can be reset from Settings.
"""

from __future__ import annotations

import math

import config
from agent.knowledge import detect_facets
from database import db

FACET_LR = {"correct": 0.15, "incorrect": 0.20, "different": 0.35}
WEIGHT_LR = {"correct": 0.06, "incorrect": 0.10, "different": 0.18}


def _normalise(weights: dict[str, float]) -> dict[str, float]:
    total = sum(weights.values()) or 1.0
    return {key: round(value / total, 4) for key, value in weights.items()}


def _clamp_weight(value: float) -> float:
    return max(config.CRITERION_MIN, min(config.CRITERION_MAX, value))


def apply_feedback(
    user_id: int,
    decision: dict,
    feedback_type: str,
    actual_choice: str | None = None,
    note: str | None = None,
) -> dict:
    """Update the profile weights from one feedback event.

    `decision` is a stored decision row (``decision_history``) whose ``result``
    holds the evaluation. Returns a summary used by the UI to show the change.
    """
    if feedback_type not in {"correct", "incorrect", "different"}:
        raise ValueError("Unknown feedback type.")

    result = decision.get("result") or {}
    evaluations = {option["label"]: option for option in result.get("options", [])}
    winner = result.get("winner")
    if not evaluations or not winner:
        raise ValueError("This decision has no stored evaluation to learn from.")

    if feedback_type == "different":
        if not actual_choice:
            raise ValueError("Select the option you would actually pick.")
        if actual_choice not in evaluations:
            raise ValueError("That option was not part of this decision.")
        target_label = actual_choice
    elif feedback_type == "incorrect":
        # The user rejected the prediction without naming an alternative:
        # learn toward the strongest alternative instead.
        target_label = result.get("runner_up") or winner
    else:
        target_label = winner

    current = {key: float(value) for key, value in (result.get("weights") or config.DEFAULT_CRITERION_WEIGHTS).items()}
    for key, value in config.DEFAULT_CRITERION_WEIGHTS.items():
        current.setdefault(key, value)
    current = _normalise(current)

    target = evaluations.get(target_label) or evaluations[winner]
    reference = evaluations[winner]
    lr = WEIGHT_LR[feedback_type]

    signals: dict[str, float] = {}
    changes: dict[str, float] = {}
    updated: dict[str, float] = {}

    for criterion in current:
        target_score = float(target.get("scores", {}).get(criterion) or 50.0)
        if feedback_type == "correct":
            average_score = sum(
                float(option.get("scores", {}).get(criterion) or 50.0)
                for option in evaluations.values()
            ) / len(evaluations)
            signal = (target_score - average_score) / 100
        else:
            reference_score = float(reference.get("scores", {}).get(criterion) or 50.0)
            signal = (target_score - reference_score) / 100
        signals[criterion] = round(signal, 4)
        new_value = _clamp_weight(current[criterion] * math.exp(lr * signal))
        updated[criterion] = new_value

    updated = _normalise(updated)
    for criterion, value in updated.items():
        changes[criterion] = round(value - current[criterion], 4)

    db.set_preferences(user_id, "criterion_weight", updated)

    # --- facet learning (slow channel) ------------------------------------
    learned_facets: dict[str, float] = {}
    existing = db.get_preferences(user_id, "facet_signal")
    facet_lr = FACET_LR[feedback_type]
    target_facets = target.get("facets") or detect_facets(target_label)
    for facet, strength in target_facets.items():
        if strength < 0.3:
            continue
        previous = float(existing.get(facet, 0.5))
        blended = max(0.0, min(1.0, previous * (1 - facet_lr) + strength * facet_lr))
        learned_facets[facet] = round(blended, 3)
        db.set_preference(user_id, "facet_signal", facet, blended)

    delta_payload = {
        "criterion_signals": signals,
        "weight_changes": changes,
        "weights_after": updated,
        "target_option": target_label,
        "facets_learned": learned_facets,
    }
    db.add_feedback(
        user_id,
        int(decision.get("id") or 0),
        feedback_type,
        actual_choice=target_label if feedback_type == "different" else None,
        note=note,
        weight_delta=delta_payload,
    )

    raised = sorted(changes.items(), key=lambda item: item[1], reverse=True)
    lowered = sorted(changes.items(), key=lambda item: item[1])
    message_parts = []
    if raised and raised[0][1] > 0:
        message_parts.append(
            f"increased {config.CRITERION_LABELS[raised[0][0]].lower()} by {round(raised[0][1] * 100, 1)} pts"
        )
    if lowered and lowered[0][1] < 0:
        message_parts.append(
            f"reduced {config.CRITERION_LABELS[lowered[0][0]].lower()} by {round(abs(lowered[0][1]) * 100, 1)} pts"
        )

    return {
        "weights": updated,
        "changes": changes,
        "facets": learned_facets,
        "target_option": target_label,
        "message": "The profile weights were updated: " + (", ".join(message_parts) or "no material change"),
        "feedback_type": feedback_type,
    }


def simulate_learning_curve(user_id: int) -> list[dict]:
    """Rebuild the weight trajectory from stored feedback (for analytics)."""
    events = db.get_feedback(user_id, limit=100)
    curve: list[dict] = []
    running = dict(config.DEFAULT_CRITERION_WEIGHTS)
    for index, event in enumerate(events, start=1):
        delta = event.get("weight_delta") or {}
        after = delta.get("weights_after") or {}
        if after:
            running = {key: float(value) for key, value in after.items()}
        point = {"event": index, "type": event["feedback_type"], "created_at": event["created_at"]}
        point.update({key: round(float(value), 4) for key, value in running.items()})
        curve.append(point)
    return curve
