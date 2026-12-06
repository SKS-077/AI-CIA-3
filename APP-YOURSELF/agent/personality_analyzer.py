"""MODULE 3 :: transparent personality scoring.

Every dimension is a weighted blend of explicit questionnaire answers, and the
contribution of each source is returned alongside the score so the UI (and the
viva) can show exactly how a number was produced.

This is a self-report analysis for an academic project - not a clinically
validated psychometric instrument.
"""

from __future__ import annotations

from typing import Any, Iterable

# ---------------------------------------------------------------------------
# Questionnaire option lists (single source of truth for builder + analyzer)
# ---------------------------------------------------------------------------
OPTIONS: dict[str, list[str]] = {
    "age_range": ["Prefer not to say", "Under 18", "18-24", "25-34", "35-44", "45+"],
    "group_preference": ["Solo", "One-on-one", "Small group", "Large group"],
    "communication_style": [
        "Direct & concise",
        "Warm & supportive",
        "Analytical & detailed",
        "Playful & casual",
    ],
    "decision_style": [
        "Analyse every option",
        "Trust my gut",
        "Ask people I trust",
        "Delay until the deadline",
    ],
    "study_habit": [
        "Fixed timetable",
        "Plan roughly, adapt daily",
        "Last-minute sprints",
        "Whenever I feel like it",
    ],
    "work_environment": [
        "Quiet and alone",
        "Busy cafe or co-working",
        "Team room",
        "Flexible / remote",
    ],
    "motivation": ["Achievement", "Curiosity", "Recognition", "Security", "Impact", "Freedom"],
    "hobbies": [
        "Reading", "Gaming", "Music", "Sport & fitness", "Art & design", "Coding",
        "Travel", "Photography", "Cooking", "Writing", "Films & series",
        "Volunteering", "Entrepreneurship", "Debating",
    ],
    "personality_tags": [
        "Curious", "Ambitious", "Calm", "Creative", "Empathetic", "Logical",
        "Adventurous", "Disciplined", "Humorous", "Independent", "Sociable",
        "Detail-oriented",
    ],
    "priorities": [
        "Academic excellence", "Career growth", "Health & fitness", "Relationships",
        "Financial security", "Creativity", "Personal freedom", "Continuous learning",
    ],
}

# ---------------------------------------------------------------------------
# Dimension metadata (order matters for the radar chart)
# ---------------------------------------------------------------------------
DIMENSIONS: list[dict[str, str]] = [
    {"key": "extraversion", "label": "Extraversion", "low": "Solitary", "high": "Social",
     "blurb": "Where your energy comes from - people or solitude."},
    {"key": "intuition", "label": "Intuition", "low": "Analytical", "high": "Intuitive",
     "blurb": "How you prefer to make sense of information."},
    {"key": "risk_tolerance", "label": "Risk appetite", "low": "Cautious", "high": "Bold",
     "blurb": "Your comfort with uncertainty and downside."},
    {"key": "planning", "label": "Planning", "low": "Spontaneous", "high": "Structured",
     "blurb": "How much structure you build before acting."},
    {"key": "collaboration", "label": "Collaboration", "low": "Independent", "high": "Collaborative",
     "blurb": "Whether you prefer working with others or alone."},
    {"key": "decisiveness", "label": "Decisiveness", "low": "Deliberate", "high": "Decisive",
     "blurb": "How quickly you move from thinking to choosing."},
    {"key": "openness", "label": "Openness", "low": "Familiar", "high": "Exploratory",
     "blurb": "Appetite for new ideas, novelty and variety."},
    {"key": "ambition", "label": "Ambition", "low": "Content", "high": "Driven",
     "blurb": "How strongly you push toward long-range achievement."},
]

DIMENSION_KEYS = [dim["key"] for dim in DIMENSIONS]
DIMENSION_LABELS = {dim["key"]: dim["label"] for dim in DIMENSIONS}

# ---------------------------------------------------------------------------
# Lookup tables that turn categories into 0-100 anchors
# ---------------------------------------------------------------------------
GROUP_SCORES = {"Solo": 12, "One-on-one": 45, "Small group": 72, "Large group": 95}
COMM_SCORES = {
    "Direct & concise": 45,
    "Warm & supportive": 72,
    "Analytical & detailed": 20,
    "Playful & casual": 78,
}
DECISION_STYLE_SCORES = {
    "Analyse every option": 12,
    "Trust my gut": 88,
    "Ask people I trust": 52,
    "Delay until the deadline": 40,
}
STUDY_SCORES = {
    "Fixed timetable": 90,
    "Plan roughly, adapt daily": 62,
    "Last-minute sprints": 22,
    "Whenever I feel like it": 30,
}
WORK_ENV_SCORES = {
    "Quiet and alone": 15,
    "Busy cafe or co-working": 70,
    "Team room": 85,
    "Flexible / remote": 50,
}
MOTIVATION_RISK = {
    "Achievement": 62, "Curiosity": 72, "Recognition": 50,
    "Security": 22, "Impact": 58, "Freedom": 78,
}
MOTIVATION_AMBITION = {
    "Achievement": 90, "Curiosity": 60, "Recognition": 82,
    "Security": 45, "Impact": 78, "Freedom": 62,
}
MOTIVATION_OPENNESS = {
    "Achievement": 60, "Curiosity": 95, "Recognition": 55,
    "Security": 30, "Impact": 70, "Freedom": 80,
}

REQUIRED_FIELDS = [
    "display_name", "age_range", "personality_tags", "social_energy", "group_preference",
    "analytical_intuitive", "planning", "risk_tolerance", "decision_speed", "ambition",
    "motivation", "hobbies", "favourite_activities", "communication_style",
    "work_environment", "study_habit", "decision_style", "priorities", "goals",
    "strengths", "improvement_areas",
]


# ---------------------------------------------------------------------------
# Small numeric helpers
# ---------------------------------------------------------------------------
def _clamp(value: float, low: float = 0.0, high: float = 100.0) -> float:
    return max(low, min(high, value))


def _num(value: Any) -> float | None:
    try:
        if value is None or value == "":
            return None
        return float(value)
    except (TypeError, ValueError):
        return None


def _tag_score(tags: Iterable[str], positives: set[str], negatives: set[str]) -> float | None:
    tags = list(tags or [])
    pos = sum(1 for tag in tags if tag in positives)
    neg = sum(1 for tag in tags if tag in negatives)
    if pos == 0 and neg == 0:
        return None
    return _clamp(50 + 24 * pos - 24 * neg)


def _blend(parts: list[tuple[str, float | None, float]]) -> tuple[float, list[dict]]:
    """Weighted blend that ignores missing sources.

    Returns (score, contributions) where each contribution records the raw
    source value, its weight and the points it contributed to the final score.
    """
    usable = [(label, float(score), weight) for label, score, weight in parts if score is not None]
    total_weight = sum(weight for _, _, weight in usable)
    if total_weight <= 0:
        return 50.0, []
    score = sum(value * weight for _, value, weight in usable) / total_weight
    contributions = [
        {
            "source": label,
            "value": round(value, 1),
            "weight": round(weight / total_weight, 3),
            "points": round(value * weight / total_weight, 1),
        }
        for label, value, weight in usable
    ]
    return round(_clamp(score), 1), contributions


# ---------------------------------------------------------------------------
# Main analysis
# ---------------------------------------------------------------------------
def answered_fields(answers: dict) -> list[str]:
    present = []
    for key in REQUIRED_FIELDS:
        value = answers.get(key)
        if isinstance(value, (list, tuple, set)):
            if len(value) > 0:
                present.append(key)
        elif isinstance(value, str):
            if value.strip() and value.strip() != "Prefer not to say":
                present.append(key)
        elif value is not None:
            present.append(key)
    return present


def completeness(answers: dict) -> float:
    return round(len(answered_fields(answers)) / len(REQUIRED_FIELDS), 3)


def analyze(answers: dict) -> dict:
    """Return scores, per-source contributions, archetype and a written summary."""
    answers = answers or {}
    tags = answers.get("personality_tags") or []
    hobbies = answers.get("hobbies") or []
    priorities = answers.get("priorities") or []

    social_energy = _num(answers.get("social_energy"))
    intuition_slider = _num(answers.get("analytical_intuitive"))
    planning_slider = _num(answers.get("planning"))
    risk_slider = _num(answers.get("risk_tolerance"))
    speed_slider = _num(answers.get("decision_speed"))
    ambition_slider = _num(answers.get("ambition"))

    group = answers.get("group_preference")
    comm = answers.get("communication_style")
    decision_style = answers.get("decision_style")
    study_habit = answers.get("study_habit")
    work_env = answers.get("work_environment")
    motivation = answers.get("motivation")

    scores: dict[str, float] = {}
    explanations: list[dict] = []

    def build(key: str, parts: list[tuple[str, float | None, float]]) -> None:
        score, contribs = _blend(parts)
        scores[key] = score
        for item in contribs:
            explanations.append(
                {
                    "dimension": DIMENSION_LABELS[key],
                    "key": key,
                    "source": item["source"],
                    "value": item["value"],
                    "weight": item["weight"],
                    "points": item["points"],
                }
            )

    build("extraversion", [
        ("Social energy slider", social_energy, 0.55),
        ("Preferred group size", GROUP_SCORES.get(group), 0.25),
        ("Personality tags", _tag_score(tags, {"Sociable", "Humorous", "Adventurous"}, {"Independent", "Calm"}), 0.20),
    ])
    build("intuition", [
        ("Analytical vs intuitive slider", intuition_slider, 0.55),
        ("Decision style", DECISION_STYLE_SCORES.get(decision_style), 0.25),
        ("Communication style", COMM_SCORES.get(comm), 0.20),
    ])
    build("risk_tolerance", [
        ("Risk tolerance slider", risk_slider, 0.65),
        ("Core motivation", MOTIVATION_RISK.get(motivation), 0.20),
        ("Personality tags", _tag_score(tags, {"Adventurous", "Ambitious"}, {"Calm", "Disciplined"}), 0.15),
    ])
    build("planning", [
        ("Planning slider", planning_slider, 0.55),
        ("Study habit", STUDY_SCORES.get(study_habit), 0.25),
        ("Decision style", (100 - DECISION_STYLE_SCORES[decision_style]) if decision_style in DECISION_STYLE_SCORES else None, 0.20),
    ])
    build("collaboration", [
        ("Preferred group size", GROUP_SCORES.get(group), 0.35),
        ("Work environment", WORK_ENV_SCORES.get(work_env), 0.35),
        ("Communication style", COMM_SCORES.get(comm), 0.30),
    ])
    build("decisiveness", [
        ("Decision speed slider", speed_slider, 0.60),
        ("Decision style", DECISION_STYLE_SCORES.get(decision_style), 0.25),
        ("Personality tags", _tag_score(tags, {"Ambitious", "Logical"}, {"Calm", "Detail-oriented"}), 0.15),
    ])
    build("openness", [
        ("Personality tags", _tag_score(tags, {"Curious", "Creative", "Adventurous"}, {"Calm", "Detail-oriented"}), 0.35),
        ("Hobby breadth", min(100.0, len(hobbies) * 14.0) if hobbies else None, 0.30),
        ("Core motivation", MOTIVATION_OPENNESS.get(motivation), 0.35),
    ])
    build("ambition", [
        ("Ambition slider", ambition_slider, 0.50),
        ("Core motivation", MOTIVATION_AMBITION.get(motivation), 0.30),
        ("Priority breadth", min(100.0, len(priorities) * 16.0) if priorities else None, 0.20),
    ])

    fill = completeness(answers)
    archetype = _archetype(scores)
    strengths, watchouts = _strengths_and_watchouts(scores)

    return {
        "scores": scores,
        "explanations": explanations,
        "archetype": archetype,
        "summary": _summary(answers, scores, archetype),
        "strengths": strengths,
        "watchouts": watchouts,
        "completeness": fill,
        "answered": len(answered_fields(answers)),
        "total_items": len(REQUIRED_FIELDS),
        "confidence": round(min(0.95, 0.40 + 0.55 * fill), 2),
    }


def _archetype(scores: dict[str, float]) -> dict[str, str]:
    extra = scores.get("extraversion", 50)
    plan = scores.get("planning", 50)
    risk = scores.get("risk_tolerance", 50)
    intuitive = scores.get("intuition", 50)
    openness = scores.get("openness", 50)
    ambition = scores.get("ambition", 50)

    if extra >= 60 and risk >= 60:
        name, blurb = "The Bold Connector", "You move toward people and novelty at the same time - momentum is your natural fuel."
    elif extra >= 60 and plan >= 60:
        name, blurb = "The Social Architect", "You like people and you like structure - you build systems that others can join."
    elif extra >= 60:
        name, blurb = "The Open Collaborator", "You think out loud and recharge in company, with a flexible rather than rigid rhythm."
    elif plan >= 60 and intuitive < 50:
        name, blurb = "The Quiet Strategist", "You work best in focused depth, with a plan and a clear line of reasoning."
    elif plan >= 60:
        name, blurb = "The Considered Planner", "You trust preparation, but you leave room for instinct when the data runs out."
    elif risk >= 60 and openness >= 60:
        name, blurb = "The Curious Explorer", "You are drawn to the unfamiliar and you adapt quickly when the plan changes."
    elif ambition >= 65:
        name, blurb = "The Independent Achiever", "You chase outcomes on your own terms, with autonomy as a core need."
    else:
        name, blurb = "The Independent Thinker", "You prefer depth over volume, and you process decisions privately before acting."
    return {"name": name, "blurb": blurb}


def _strengths_and_watchouts(scores: dict[str, float]) -> tuple[list[str], list[str]]:
    strengths: list[str] = []
    watchouts: list[str] = []
    if scores.get("openness", 50) >= 65:
        strengths.append("Curiosity and exploratory thinking")
    if scores.get("planning", 50) >= 65:
        strengths.append("Structure and follow-through")
    if scores.get("extraversion", 50) >= 65:
        strengths.append("Social energy and relationship building")
    if scores.get("extraversion", 50) <= 40:
        strengths.append("Deep, uninterrupted independent focus")
    if scores.get("risk_tolerance", 50) >= 65:
        strengths.append("Willingness to take calculated risks")
    if scores.get("decisiveness", 50) >= 65:
        strengths.append("Fast, decisive judgement")
    if scores.get("collaboration", 50) >= 65:
        strengths.append("Collaborative teamwork")
    if scores.get("ambition", 50) >= 65:
        strengths.append("Ambition and long-range drive")

    if scores.get("planning", 50) <= 40:
        watchouts.append("Unstructured planning can push work toward deadlines")
    if scores.get("decisiveness", 50) <= 40:
        watchouts.append("Slow commitment can cost opportunities")
    if scores.get("risk_tolerance", 50) >= 75:
        watchouts.append("High risk appetite needs a downside check")
    if scores.get("extraversion", 50) <= 35:
        watchouts.append("Networking may need deliberate scheduling")
    if not watchouts:
        watchouts.append("Balanced profile - keep testing it with real decisions")
    return strengths, watchouts


def _summary(answers: dict, scores: dict[str, float], archetype: dict) -> str:
    name = (answers.get("display_name") or "This profile").strip()
    extra = scores.get("extraversion", 50)
    plan = scores.get("planning", 50)
    risk = scores.get("risk_tolerance", 50)
    intuitive = scores.get("intuition", 50)
    comm = answers.get("communication_style") or "a direct style"
    motivation = answers.get("motivation") or "achievement"

    social_line = (
        "draws energy from people and conversation" if extra >= 55
        else "recharges in smaller, quieter settings"
    )
    plan_line = (
        "works with a structured, plan-first rhythm" if plan >= 55
        else "prefers a flexible, adapt-as-you-go rhythm"
    )
    risk_line = (
        "is comfortable with calculated risk" if risk >= 55
        else "is drawn to stability and predictable outcomes"
    )
    think_line = (
        "leans on intuition when the data runs out" if intuitive >= 55
        else "leans on analysis before committing"
    )
    return (
        f"{name} reads as {archetype['name']}: someone who {social_line}, {plan_line}, "
        f"{risk_line} and {think_line}. The preferred communication style is {comm.lower()}, "
        f"and the strongest driver is {str(motivation).lower()}."
    )
