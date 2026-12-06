"""MODULE 7 :: profile management, knowledge representation and retrieval.

`KnowledgeBase` is the agent's working memory for one user. It loads the saved
profile, the personality measurement, the adaptive weights, the goals and the
feedback statistics from SQLite, and exposes them as an interpretable model
that the reasoning and decision modules consume.

Nothing is cached between turns, so a profile edit is immediately visible to
the twin - persistence lives in SQLite, not in process memory.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Iterable

import config
from agent import personality_analyzer as pa
from agent.knowledge import (
    FACET_LABELS,
    PRIORITY_FACETS,
    content_tokens,
    detect_facets,
    facet_phrase,
)
from database import db


# ---------------------------------------------------------------------------
# Retrieval index: which profile attributes are relevant to which facets
# ---------------------------------------------------------------------------
PREFERENCE_INDEX: list[dict] = [
    {"key": "risk_tolerance", "label": "Risk tolerance",
     "facets": ("adventure", "novelty", "security", "saving", "spending"),
     "aliases": ("risk", "safe", "bold", "gamble")},
    {"key": "extraversion", "label": "Extraversion",
     "facets": ("social", "solitude", "fun"),
     "aliases": ("people", "social", "friends", "alone")},
    {"key": "planning", "label": "Planning style",
     "facets": ("structure", "spontaneity", "discipline"),
     "aliases": ("plan", "schedule", "routine", "deadline")},
    {"key": "intuition", "label": "Analytical vs intuitive",
     "facets": ("structure", "novelty"),
     "aliases": ("gut", "analyse", "analyze", "logic", "instinct")},
    {"key": "collaboration", "label": "Collaboration",
     "facets": ("social", "autonomy", "team"),
     "aliases": ("team", "group", "work with", "independent")},
    {"key": "decisiveness", "label": "Decisiveness",
     "facets": ("spontaneity", "structure"),
     "aliases": ("decide", "quick", "slow", "hesitate")},
    {"key": "openness", "label": "Openness",
     "facets": ("novelty", "creativity", "adventure", "learning"),
     "aliases": ("new", "creative", "curious", "explore")},
    {"key": "ambition", "label": "Ambition",
     "facets": ("career", "recognition", "learning"),
     "aliases": ("ambition", "career", "achieve", "goal")},
    {"key": "motivation", "label": "Core motivation",
     "facets": ("career", "impact", "recognition", "security", "fun"),
     "aliases": ("motivat", "drive", "why")},
    {"key": "work_environment", "label": "Preferred environment",
     "facets": ("social", "solitude", "structure", "comfort"),
     "aliases": ("environment", "workplace", "office", "study space")},
    {"key": "decision_style", "label": "Decision style",
     "facets": ("structure", "spontaneity", "social"),
     "aliases": ("decision", "choose", "options")},
    {"key": "communication_style", "label": "Communication style",
     "facets": ("social", "comfort"),
     "aliases": ("communicat", "talk", "style", "tone")},
    {"key": "priorities", "label": "Ranked priorities",
     "facets": tuple({facet for mapping in PRIORITY_FACETS.values() for facet in mapping}),
     "aliases": ("priority", "priorit", "important", "value")},
    {"key": "goals", "label": "Saved goals",
     "facets": ("learning", "career", "health", "creativity", "impact", "family", "saving"),
     "aliases": ("goal", "aim", "future", "ambition")},
    {"key": "improvement_areas", "label": "Growth areas",
     "facets": ("discipline", "structure", "social", "health"),
     "aliases": ("improve", "weakness", "better")},
]


@dataclass
class RetrievedPreference:
    label: str
    value: str
    relevance: float
    source: str = "profile"

    def to_dict(self) -> dict:
        return {"label": self.label, "value": self.value, "relevance": self.relevance, "source": self.source}


def _clamp01(value: float) -> float:
    return max(0.0, min(1.0, value))


class KnowledgeBase:
    """Everything the agent currently 'knows' about one user."""

    def __init__(self, user_id: int):
        self.user_id = int(user_id)
        self.user = db.get_user(self.user_id) or {}
        self.profile_row = db.get_profile(self.user_id)
        self.answers: dict = (self.profile_row or {}).get("answers", {}) or {}
        self.personality = db.get_personality(self.user_id)
        self.scores: dict[str, float] = dict(self.personality["scores"]) if self.personality else {}
        self.analysis: dict = dict(self.personality["details"]) if self.personality else {}
        self.goals = db.get_goals(self.user_id)
        self.feedback = db.feedback_stats(self.user_id)
        self.saved_weights = db.get_preferences(self.user_id, "criterion_weight")
        self.facet_signals = db.get_preferences(self.user_id, "facet_signal")
        self._pref_cache: dict[str, float] | None = None

    # -- basic state -------------------------------------------------------
    @property
    def has_profile(self) -> bool:
        return bool(self.profile_row)

    @property
    def has_scores(self) -> bool:
        return bool(self.scores)

    @property
    def display_name(self) -> str:
        return (self.answers.get("display_name") or self.user.get("username") or "there").strip()

    @property
    def communication_style(self) -> str:
        return self.answers.get("communication_style") or "Direct & concise"

    @property
    def archetype(self) -> str:
        return (self.analysis.get("archetype") or {}).get("name") or "Unmeasured profile"

    @property
    def completeness(self) -> float:
        if self.analysis.get("completeness") is not None:
            return float(self.analysis["completeness"])
        return pa.completeness(self.answers)

    @property
    def profile_age_hours(self) -> float | None:
        stamp = (self.profile_row or {}).get("updated_at")
        if not stamp:
            return None
        try:
            from datetime import datetime, timezone

            updated = datetime.fromisoformat(stamp)
            if updated.tzinfo is None:
                updated = updated.replace(tzinfo=timezone.utc)
            return round((datetime.now(timezone.utc) - updated).total_seconds() / 3600, 1)
        except ValueError:
            return None

    # -- weights -----------------------------------------------------------
    def criterion_weights(self) -> dict[str, float]:
        weights = dict(config.DEFAULT_CRITERION_WEIGHTS)
        for key, value in self.saved_weights.items():
            if key in weights:
                try:
                    weights[key] = float(value)
                except (TypeError, ValueError):
                    continue
        total = sum(weights.values()) or 1.0
        return {key: round(value / total, 4) for key, value in weights.items()}

    # -- preference vector -------------------------------------------------
    def preference_vector(self) -> dict[str, float]:
        """Map the personality model onto the shared facet vocabulary (0..1)."""
        if self._pref_cache is not None:
            return dict(self._pref_cache)

        if not self.scores:
            base = {facet: 0.5 for facet in FACET_LABELS}
        else:
            extra = self.scores.get("extraversion", 50) / 100
            intuitive = self.scores.get("intuition", 50) / 100
            risk = self.scores.get("risk_tolerance", 50) / 100
            planning = self.scores.get("planning", 50) / 100
            collab = self.scores.get("collaboration", 50) / 100
            decisive = self.scores.get("decisiveness", 50) / 100
            openness = self.scores.get("openness", 50) / 100
            ambition = self.scores.get("ambition", 50) / 100

            base = {
                "social": extra,
                "solitude": 1 - extra,
                "adventure": _clamp01(0.55 * risk + 0.45 * openness),
                "novelty": _clamp01(0.55 * openness + 0.45 * risk),
                "security": _clamp01(1 - risk),
                "structure": planning,
                "spontaneity": _clamp01(0.65 * (1 - planning) + 0.35 * decisive),
                "learning": _clamp01(0.5 * openness + 0.5 * ambition),
                "career": ambition,
                "creativity": openness,
                "health": 0.5,
                "saving": _clamp01(1 - 0.85 * risk),
                "spending": _clamp01(0.75 * risk),
                "effort_high": _clamp01(0.45 * ambition + 0.25 * planning),
                "effort_low": _clamp01(1 - 0.6 * ambition),
                "recognition": _clamp01(0.7 * ambition),
                "impact": _clamp01(0.55 * openness + 0.25 * ambition),
                "family": 0.5,
                "fun": _clamp01(0.55 * extra + 0.35 * (1 - planning)),
                "comfort": _clamp01(0.7 * (1 - risk) + 0.15),
                "autonomy": _clamp01(1 - 0.75 * collab),
                "discipline": planning,
            }
            # Intuition slightly raises comfort with unstructured novelty.
            base["novelty"] = _clamp01(base["novelty"] + 0.12 * intuitive)

        for rank, priority in enumerate(self.answers.get("priorities") or []):
            weight = max(0.4, 1.0 - 0.2 * rank)
            for facet, strength in PRIORITY_FACETS.get(priority, {}).items():
                base[facet] = _clamp01(base.get(facet, 0.5) + 0.22 * weight * strength)

        # Learned signals from user feedback are blended in, never dominant.
        for facet, signal in self.facet_signals.items():
            if facet in base:
                base[facet] = _clamp01(0.82 * base[facet] + 0.18 * float(signal))

        self._pref_cache = {key: round(value, 3) for key, value in base.items()}
        return dict(self._pref_cache)

    # -- text views --------------------------------------------------------
    def goal_text(self) -> str:
        parts = [f"{goal['title']} {goal.get('rationale') or ''}" for goal in self.goals if goal["status"] != "abandoned"]
        parts.append(self.answers.get("goals") or "")
        parts.append(self.answers.get("improvement_areas") or "")
        return " ".join(str(part) for part in parts)

    def priority_text(self) -> str:
        return " ".join(self.answers.get("priorities") or [])

    def goal_facet_vector(self) -> dict[str, float]:
        vec = detect_facets(self.goal_text())
        for rank, priority in enumerate(self.answers.get("priorities") or []):
            weight = max(0.4, 1.0 - 0.2 * rank)
            for facet, strength in PRIORITY_FACETS.get(priority, {}).items():
                vec[facet] = max(vec.get(facet, 0.0), round(min(1.0, 0.75 * weight * max(strength, 0.0)), 3))
        return vec

    def goal_tokens(self) -> set[str]:
        return content_tokens(self.goal_text())

    # -- retrieval ---------------------------------------------------------
    def _entry_value(self, key: str) -> str | None:
        if key in pa.DIMENSION_LABELS and key in self.scores:
            value = self.scores[key]
            dim = next((d for d in pa.DIMENSIONS if d["key"] == key), None)
            band = "high" if value >= 65 else ("low" if value <= 35 else "balanced")
            label = ""
            if dim:
                label = dim["high"] if band == "high" else (dim["low"] if band == "low" else "balanced")
            return f"{round(value)}/100 ({band}, {label.lower()})" if label else f"{round(value)}/100"
        if key == "motivation":
            return self.answers.get("motivation")
        if key == "work_environment":
            return self.answers.get("work_environment")
        if key == "decision_style":
            return self.answers.get("decision_style")
        if key == "communication_style":
            return self.answers.get("communication_style")
        if key == "priorities":
            priorities = self.answers.get("priorities") or []
            return ", ".join(f"{index + 1}. {value}" for index, value in enumerate(priorities)) or None
        if key == "goals":
            titles = [goal["title"] for goal in self.goals if goal["status"] == "active"][:3]
            return "; ".join(titles) or (self.answers.get("goals") or None)
        if key == "improvement_areas":
            return self.answers.get("improvement_areas")
        return None

    def retrieve_preferences(self, query: str, limit: int = 6) -> list[RetrievedPreference]:
        """Rank the profile attributes that matter for *query*."""
        facets = detect_facets(query)
        low = (query or "").lower()
        results: list[RetrievedPreference] = []
        for entry in PREFERENCE_INDEX:
            relevance = max((facets.get(facet, 0.0) for facet in entry["facets"]), default=0.0)
            if any(alias in low for alias in entry.get("aliases", ())):
                relevance += 0.6
            if relevance <= 0:
                continue
            value = self._entry_value(entry["key"])
            if not value:
                continue
            results.append(
                RetrievedPreference(
                    label=entry["label"],
                    value=str(value),
                    relevance=round(min(relevance, 1.5), 2),
                )
            )
        results.sort(key=lambda item: item.relevance, reverse=True)

        if not results and self.scores:
            ranked = sorted(self.scores.items(), key=lambda item: abs(item[1] - 50), reverse=True)[:3]
            for key, value in ranked:
                results.append(
                    RetrievedPreference(
                        label=pa.DIMENSION_LABELS.get(key, key),
                        value=f"{round(value)}/100",
                        relevance=0.2,
                        source="personality fallback",
                    )
                )
        return results[:limit]

    # -- views for prompts / UI -------------------------------------------
    def profile_facts(self, limit: int = 8) -> list[str]:
        facts: list[str] = []
        for dim in pa.DIMENSIONS:
            key = dim["key"]
            if key in self.scores:
                value = self.scores[key]
                band = "high" if value >= 65 else ("low" if value <= 35 else "balanced")
                facts.append(f"{dim['label']}: {round(value)}/100 ({band})")
        for label, key in (
            ("Core motivation", "motivation"),
            ("Communication style", "communication_style"),
            ("Preferred environment", "work_environment"),
            ("Decision style", "decision_style"),
        ):
            value = self.answers.get(key)
            if value:
                facts.append(f"{label}: {value}")
        priorities = self.answers.get("priorities") or []
        if priorities:
            facts.append("Priorities: " + ", ".join(priorities))
        active_goals = [goal["title"] for goal in self.goals if goal["status"] == "active"][:3]
        if active_goals:
            facts.append("Active goals: " + "; ".join(active_goals))
        return facts[:limit]

    def context_block(self) -> str:
        """Compact profile context handed to the optional LLM layer."""
        lines = [f"Display name: {self.display_name}"]
        if self.answers.get("age_range") and self.answers["age_range"] != "Prefer not to say":
            lines.append(f"Age range: {self.answers['age_range']}")
        lines.extend(self.profile_facts(limit=12))
        strengths = self.answers.get("strengths")
        if strengths:
            lines.append(f"Self-described strengths: {strengths}")
        improvements = self.answers.get("improvement_areas")
        if improvements:
            lines.append(f"Self-described growth areas: {improvements}")
        hobbies = self.answers.get("hobbies") or []
        if hobbies:
            lines.append("Hobbies: " + ", ".join(hobbies))
        weights = self.criterion_weights()
        lines.append(
            "Decision criterion weights: "
            + ", ".join(f"{config.CRITERION_LABELS[key]} {round(value * 100)}%" for key, value in weights.items())
        )
        if self.feedback["total"]:
            lines.append(f"Feedback rounds so far: {self.feedback['total']}")
        return "\n".join(lines)

    def summary_card(self) -> dict:
        return {
            "name": self.display_name,
            "archetype": self.archetype,
            "communication_style": self.communication_style,
            "completeness": round(self.completeness * 100),
            "has_scores": self.has_scores,
            "feedback_rounds": self.feedback["total"],
            "goals": [goal["title"] for goal in self.goals if goal["status"] == "active"],
        }
