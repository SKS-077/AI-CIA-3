"""Knowledge representation for the agent.

This module is the agent's *ontology*: the small, explicit vocabulary that
connects free text ("should I go to the party or study?") to the user model
(personality dimensions, priorities, goals). Nothing here is learned from a
black-box model - every mapping can be read and defended.
"""

from __future__ import annotations

import re
from functools import lru_cache

# ---------------------------------------------------------------------------
# Behavioural facets
# ---------------------------------------------------------------------------
# A facet is an interpretable behavioural signal that both an option and a
# preference can be expressed in. Keeping one shared vocabulary is what lets
# the decision engine compare "attend the party" with "high extraversion".
FACET_INFO: list[tuple[str, str, str]] = [
    ("social", "Social", "Time with people, groups and conversation"),
    ("solitude", "Solitude", "Alone time, quiet and uninterrupted focus"),
    ("adventure", "Adventure", "Novel places, movement and exploration"),
    ("novelty", "Novelty", "New ideas, change and unfamiliar situations"),
    ("security", "Security", "Stability, predictability and low downside"),
    ("structure", "Structure", "Plans, routines and clear expectations"),
    ("spontaneity", "Spontaneity", "Flexibility and acting in the moment"),
    ("learning", "Learning", "Skill growth, study and understanding"),
    ("career", "Career", "Work progress, roles and professional identity"),
    ("creativity", "Creativity", "Making, designing and original expression"),
    ("health", "Health", "Sleep, movement, food and recovery"),
    ("saving", "Saving", "Protecting money and long-term security"),
    ("spending", "Spending", "Enjoying money now"),
    ("effort_high", "High effort", "Demanding, sustained or intense work"),
    ("effort_low", "Low effort", "Light, easy or low-commitment action"),
    ("recognition", "Recognition", "Status, praise and visible achievement"),
    ("impact", "Impact", "Helping others and contributing beyond yourself"),
    ("family", "Family", "Family, home and close duty"),
    ("fun", "Fun", "Enjoyment, play and celebration"),
    ("comfort", "Comfort", "Rest, ease and familiarity"),
    ("autonomy", "Autonomy", "Independence and control over your choices"),
    ("discipline", "Discipline", "Consistency, habits and self-management"),
]

FACET_LABELS: dict[str, str] = {key: label for key, label, _ in FACET_INFO}
FACET_DESCRIPTIONS: dict[str, str] = {key: desc for key, _, desc in FACET_INFO}

FACET_KEYWORDS: dict[str, tuple[str, ...]] = {
    "social": (
        "friend", "friends", "party", "parties", "team", "people", "group", "crowd",
        "social", "network", "networking", "together", "classmate", "hang", "event",
        "club", "meetup", "conversation", "roommate", "dinner", "reunion",
    ),
    "solitude": (
        "alone", "solo", "quiet", "myself", "independent", "library", "privacy",
        "undisturbed", "single", "isolated", "solitary", "uninterrupted",
    ),
    "adventure": (
        "travel", "abroad", "move", "adventure", "explore", "mountain", "trip",
        "hike", "trek", "city", "backpack", "road", "camp", "flight",
    ),
    "novelty": (
        "new", "try", "experiment", "innovation", "unfamiliar", "change", "different",
        "switch", "pivot", "first", "novel", "explore", "unexpected",
    ),
    "security": (
        "safe", "stable", "stability", "secure", "guarantee", "savings", "steady",
        "risk-free", "familiar", "comfortable", "pension", "certain", "reliable",
        "predictable", "backup",
    ),
    "structure": (
        "plan", "planning", "schedule", "routine", "timetable", "prepare", "organise",
        "organize", "checklist", "syllabus", "revision", "calendar", "deadline",
    ),
    "spontaneity": (
        "spontaneous", "impromptu", "last-minute", "flexible", "flexibility",
        "go with the flow", "sudden", "unplanned", "now", "tonight",
    ),
    "learning": (
        "study", "studying", "learn", "course", "exam", "skill", "read", "tutorial",
        "practice", "degree", "research", "assignment", "revise", "lecture",
        "semester", "certification", "workshop", "book",
    ),
    "career": (
        "job", "career", "intern", "internship", "promotion", "offer", "salary",
        "company", "boss", "interview", "resume", "cv", "startup", "role",
        "employer", "freelance", "client", "project",
    ),
    "creativity": (
        "create", "creative", "design", "write", "writing", "art", "music", "draw",
        "story", "invent", "brainstorm", "paint", "film", "content", "build",
    ),
    "health": (
        "sleep", "gym", "exercise", "health", "workout", "diet", "walk", "rest",
        "recovery", "mental", "stress", "burnout", "meditate", "run", "water",
    ),
    "saving": (
        "save", "saving", "budget", "cheap", "expense", "debt", "invest",
        "passive income", "frugal", "savings", "afford", "cost", "price",
    ),
    "spending": (
        "spend", "buy", "purchase", "expensive", "luxury", "treat", "splurge",
        "shopping", "upgrade",
    ),
    "effort_high": (
        "hard", "difficult", "intense", "marathon", "all-night", "all night",
        "grind", "heavy", "demanding", "commit", "hours", "every day", "grind",
        "effort", "push", "challenging",
    ),
    "effort_low": (
        "easy", "simple", "quick", "light", "minimal", "relax", "chill", "low effort",
        "small", "brief", "short",
    ),
    "recognition": (
        "award", "recognition", "praise", "leader", "top", "prestige", "rank",
        "medal", "public", "applause", "spotlight", "win",
    ),
    "impact": (
        "help", "impact", "contribute", "community", "volunteer", "society",
        "mentor", "teach", "change the world", "give back", "nonprofit",
    ),
    "family": (
        "family", "parents", "home", "sibling", "mother", "father", "relatives",
        "duty", "cousin", "grandparent", "household",
    ),
    "fun": (
        "fun", "enjoy", "entertainment", "movie", "game", "concert", "celebrate",
        "laughter", "festival", "dance", "night out",
    ),
    "comfort": (
        "comfort", "cosy", "cozy", "relax", "ease", "familiar", "home", "calm",
        "unwind", "binge",
    ),
    "autonomy": (
        "own", "myself", "freelance", "independent", "freedom", "control", "solo",
        "own boss", "self-employed", "my way", "independently",
    ),
    "discipline": (
        "discipline", "consistent", "consistency", "habit", "routine", "commitment",
        "strict", "daily", "streak", "accountability", "regime",
    ),
}

FACET_KEYS: tuple[str, ...] = tuple(FACET_LABELS.keys())


@lru_cache(maxsize=512)
def _keyword_pattern(keyword: str) -> re.Pattern[str]:
    """Boundary-aware pattern so 'art' does not match 'start'."""
    if " " in keyword or "-" in keyword:
        return re.compile(rf"\b{re.escape(keyword)}\b", re.IGNORECASE)
    return re.compile(rf"\b{re.escape(keyword)}\w{{0,3}}\b", re.IGNORECASE)


def detect_facets(text: str) -> dict[str, float]:
    """Return {facet: strength 0..1} for the behavioural signals in *text*.

    Strength grows with the number of distinct matching keywords but saturates,
    so a single mention already counts while repetition cannot dominate:
        strength = 1 - 0.55 ** hits
    """
    low = (text or "").lower()
    found: dict[str, float] = {}
    if not low.strip():
        return found
    for facet, keywords in FACET_KEYWORDS.items():
        hits = sum(1 for kw in keywords if _keyword_pattern(kw).search(low))
        if hits:
            found[facet] = round(min(1.0, 1 - 0.55**hits), 3)
    return found


# ---------------------------------------------------------------------------
# Priorities -> facets
# ---------------------------------------------------------------------------
PRIORITY_FACETS: dict[str, dict[str, float]] = {
    "Academic excellence": {"learning": 1.0, "discipline": 0.8, "structure": 0.6, "effort_high": 0.5},
    "Career growth": {"career": 1.0, "learning": 0.6, "recognition": 0.5, "impact": 0.3},
    "Health & fitness": {"health": 1.0, "discipline": 0.6, "comfort": 0.4},
    "Relationships": {"social": 1.0, "family": 0.9, "fun": 0.5, "solitude": -0.2},
    "Financial security": {"saving": 1.0, "security": 0.9, "career": 0.4},
    "Creativity": {"creativity": 1.0, "novelty": 0.6, "autonomy": 0.5},
    "Personal freedom": {"autonomy": 1.0, "spontaneity": 0.8, "adventure": 0.6},
    "Continuous learning": {"learning": 1.0, "novelty": 0.7, "creativity": 0.4},
}

# ---------------------------------------------------------------------------
# Scenario types
# ---------------------------------------------------------------------------
SCENARIO_TYPES: dict[str, dict] = {
    "career": {
        "label": "Career & work",
        "keywords": [
            "job", "career", "internship", "promotion", "offer", "salary", "company",
            "interview", "startup", "boss", "employer", "role", "work",
        ],
        "suggested": ["Accept the new role", "Stay in the current role", "Negotiate the terms first"],
    },
    "study": {
        "label": "Study & academics",
        "keywords": [
            "study", "exam", "assignment", "semester", "course", "college", "university", "revise",
            "marks", "grade", "revision", "lecture", "project submission",
        ],
        "suggested": ["Start now with a study plan", "Take a short break first", "Study together with a classmate"],
    },
    "social": {
        "label": "Social & relationships",
        "keywords": [
            "friend", "party", "family", "relationship", "hang", "social", "roommate",
            "group", "dinner", "reunion", "date",
        ],
        "suggested": ["Attend", "Stay home", "Attend briefly, then leave early"],
    },
    "financial": {
        "label": "Money & risk",
        "keywords": [
            "money", "budget", "invest", "buy", "spend", "expensive", "loan", "savings",
            "cost", "purchase", "laptop", "subscription",
        ],
        "suggested": ["Take the financial risk", "Wait and save more", "Choose the cheaper option"],
    },
    "health": {
        "label": "Health & wellbeing",
        "keywords": [
            "sleep", "health", "gym", "exercise", "diet", "stress", "burnout", "rest",
            "workout", "tired", "exhausted",
        ],
        "suggested": ["Protect rest today", "Push through the task", "Split the work and rest blocks"],
    },
    "time": {
        "label": "Time & priorities",
        "keywords": [
            "time", "deadline", "schedule", "priorit", "busy", "today", "week",
            "timetable", "overwhelmed", "backlog", "too much",
        ],
        "suggested": ["Do the most urgent task", "Start with the quick wins", "Ask for an extension"],
    },
    "conflict": {
        "label": "Conflict & communication",
        "keywords": [
            "argument", "disagree", "conflict", "apolog", "confront", "fight",
            "misunderstand", "awkward", "upset", "told me",
        ],
        "suggested": ["Address it directly and calmly", "Let it cool down first", "Write down my points before talking"],
    },
    "opportunity": {
        "label": "New opportunity",
        "keywords": [
            "opportunity", "offer", "chance", "invite", "abroad", "move", "launch",
            "apply", "scholarship", "competition", "hackathon",
        ],
        "suggested": ["Say yes and commit", "Ask for details first", "Decline and stay focused"],
    },
    "general": {
        "label": "General decision",
        "keywords": [],
        "suggested": ["Take the first option", "Take the second option", "Postpone the decision"],
    },
}

# ---------------------------------------------------------------------------
# Language helpers
# ---------------------------------------------------------------------------
STOPWORDS: set[str] = {
    "the", "and", "for", "with", "that", "this", "from", "have", "will", "would",
    "should", "could", "about", "into", "your", "you", "they", "them", "than",
    "then", "there", "here", "what", "when", "where", "which", "while", "just",
    "very", "more", "most", "some", "any", "all", "can", "may", "might", "must",
    "also", "been", "being", "were", "was", "are", "is", "am", "be", "do", "does",
    "did", "not", "but", "out", "off", "own", "over", "under", "again", "once",
    "option", "options", "either", "between", "study", "party",
}

_WORD_RE = re.compile(r"[a-z]{4,}")


def content_tokens(text: str) -> set[str]:
    """Meaningful lowercase words, used for transparent keyword overlap."""
    return {word for word in _WORD_RE.findall((text or "").lower()) if word not in STOPWORDS}


def facet_phrase(facets: dict[str, float], limit: int = 3) -> str:
    """Human-readable list of the strongest facets, e.g. 'social, fun'."""
    top = sorted(facets.items(), key=lambda item: item[1], reverse=True)[:limit]
    return ", ".join(FACET_LABELS.get(key, key).lower() for key, _ in top) if top else "no clear lifestyle signal"
