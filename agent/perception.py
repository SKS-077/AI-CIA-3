"""PERCEPTION stage of the agent cycle.

Turns raw user text into a structured percept: what kind of question is it,
what domain is the scenario in, which options were named, which behavioural
facets are present and how urgent it looks. Everything is rule-based and
inspectable, which is exactly what the project needs at viva time.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field, asdict

from agent.knowledge import (
    SCENARIO_TYPES,
    content_tokens,
    detect_facets,
    facet_phrase,
)

# ---------------------------------------------------------------------------
# Intent rules (checked in order - first match wins)
# ---------------------------------------------------------------------------
INTENT_RULES: list[tuple[str, tuple[str, ...]]] = [
    ("identity", (
        r"\bwho are you\b", r"\bwhat are you\b", r"\babout (?:you|yourself)\b",
        r"\bare you (?:an? )?(?:ai|real|human|robot)\b", r"\byour (?:name|purpose)\b",
    )),
    ("strengths", (
        r"\bstrength", r"\bstrongest\b", r"\bqualit(?:y|ies)\b", r"\bbest qualities?\b",
        r"\bgood at\b", r"\bweakness", r"\bwhat am i like\b", r"\bpersonality\b",
        r"\bimprove about me\b",
    )),
    ("environment", (
        r"\benvironment\b", r"\bworkplace\b", r"\boffice\b", r"\bwhere .*(?:work|study)\b",
        r"\bkind of place\b", r"\bsetting\b",
    )),
    ("motivation", (
        r"\bmotivat", r"\bdrives? me\b", r"\binspir", r"\bwhat keeps me going\b",
        r"\bwhy do i\b",
    )),
    ("goals", (
        r"\bmy goals?\b", r"\bambition", r"\bwhere do i see\b", r"\bwhat should i aim\b",
        r"\bgoal advisor\b",
    )),
    ("priority_today", (
        r"\bpriorit", r"\btoday\b", r"\bthis week\b", r"\bfocus on\b",
        r"\bwhat should i do first\b", r"\bwhat should i do now\b",
    )),
    ("approach", (
        r"\bhow (?:would|do|should) i\b.*\b(?:decid|approach|handle|choose|deal)\b",
        r"\bapproach\b", r"\bdecision[- ]making\b", r"\bunder pressure\b",
    )),
    ("decision", (
        r"\bwhat would i\b", r"\bwhat would you\b", r"\bshould i\b", r"\bwhich (?:one|option)\b",
        r"\bchoose\b", r"\bvs\b", r"\bversus\b", r"\bdecide between\b", r"\bor\b.*\?",
        r"\bwhat do i pick\b",
    )),
    ("reflection", (
        r"\bwhy\b", r"\bhow do i feel\b", r"\bwhat do you think\b", r"\bdo you agree\b",
        r"\bhelp me think\b",
    )),
]

URGENCY_WORDS = {
    "urgent": 0.95, "now": 0.9, "today": 0.85, "tonight": 0.85, "tomorrow": 0.8,
    "deadline": 0.9, "immediately": 0.95, "asap": 0.95, "this week": 0.6,
    "soon": 0.6, "later": 0.25, "eventually": 0.2, "next month": 0.3,
}

_OPTION_PREFIX = re.compile(
    r"^(?:should i|i (?:could|might|can|should)|i'd |i would |either |maybe |perhaps |"
    r"option [a-z0-9]\s*[:.)-]|choice [a-z0-9]\s*[:.)-])\s*",
    re.IGNORECASE,
)
_BULLET = re.compile(r"^\s*(?:[-*\u2022]|\d+[.)]|[a-z][.)])\s+", re.IGNORECASE)


@dataclass
class Percept:
    """Structured interpretation of one user message."""

    text: str
    normalized: str
    intent: str
    scenario_type: str
    scenario_label: str
    options: list[str] = field(default_factory=list)
    facets: dict[str, float] = field(default_factory=dict)
    urgency: float = 0.4
    keywords: list[str] = field(default_factory=list)

    def to_dict(self) -> dict:
        return asdict(self)

    @property
    def facet_phrase(self) -> str:
        return facet_phrase(self.facets)


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------
def normalize(text: str) -> str:
    return re.sub(r"\s+", " ", (text or "").strip())


def _clean_option(raw: str) -> str:
    value = normalize(raw).strip(" .,:;!?-")
    value = _BULLET.sub("", value)
    value = _OPTION_PREFIX.sub("", value)
    value = value.strip(" .,:;!?-")
    if len(value) > 80:
        value = value[:77].rstrip() + "..."
    return value[:1].upper() + value[1:] if value else ""


def extract_options(text: str) -> list[str]:
    """Best-effort extraction of the choices named in free text.

    Strategies, in order of confidence:
      1. "Option A: ... / Option B: ..." or bulleted lines
      2. "between X and Y"
      3. inline "X or Y" / "X vs Y"
    """
    if not text or not text.strip():
        return []

    raw_options: list[str] = []

    labelled = re.findall(
        r"(?:option|choice)\s*[a-z0-9]\s*[:.)-]\s*([^;\n]+)", text, flags=re.IGNORECASE
    )
    if len(labelled) >= 2:
        raw_options = labelled
    else:
        bullet_lines = [
            _BULLET.sub("", line).strip()
            for line in text.splitlines()
            if _BULLET.match(line) and len(_BULLET.sub("", line).strip()) > 2
        ]
        if len(bullet_lines) >= 2:
            raw_options = bullet_lines

    if not raw_options:
        between = re.search(
            r"\bbetween\s+(.+?)\s+and\s+(.+?)(?:[.?!]|$)", text, flags=re.IGNORECASE
        )
        if between:
            raw_options = [between.group(1), between.group(2)]

    if not raw_options:
        parts = re.split(r"\s+(?:or|vs\.?|versus)\s+", text, flags=re.IGNORECASE)
        if 2 <= len(parts) <= 4:
            trimmed: list[str] = []
            for index, part in enumerate(parts):
                chunk = part
                if index == 0:
                    # Drop any leading question frame ("Should I ...").
                    chunk = re.split(r"[?.!]\s*", chunk)[0]
                    chunk = re.sub(
                        r"^.*?(?:\b(?:should|shall|do|would|could|can)\s+i\b|\bi\s+(?:want|need|have)\s+to)\s+",
                        "",
                        chunk,
                        flags=re.IGNORECASE,
                    )
                else:
                    chunk = re.split(r"[?.!]\s*", chunk)[0]
                trimmed.append(chunk)
            raw_options = trimmed

    cleaned: list[str] = []
    for option in raw_options:
        value = _clean_option(option)
        if len(value) < 2:
            continue
        if value.lower() not in {existing.lower() for existing in cleaned}:
            cleaned.append(value)
    return cleaned[:5]


def classify_intent(text: str) -> str:
    low = (text or "").lower()
    if not low.strip():
        return "reflection"
    for intent, patterns in INTENT_RULES:
        for pattern in patterns:
            if re.search(pattern, low):
                return intent
    if re.search(r"^\s*(hi|hey|hello|yo|thanks|thank you|good (?:morning|evening))\b", low):
        return "smalltalk"
    return "reflection"


def classify_scenario(text: str) -> str:
    low = (text or "").lower()
    scores: dict[str, int] = {}
    for key, meta in SCENARIO_TYPES.items():
        if key == "general":
            continue
        scores[key] = sum(1 for kw in meta["keywords"] if re.search(rf"\b{re.escape(kw)}", low))
    best = max(scores, key=lambda key: scores[key]) if scores else "general"
    return best if scores.get(best, 0) > 0 else "general"


def estimate_urgency(text: str) -> float:
    low = (text or "").lower()
    found = [value for word, value in URGENCY_WORDS.items() if word in low]
    return round(max(found) if found else 0.4, 2)


def perceive(text: str, intent: str | None = None, scenario_type: str | None = None) -> Percept:
    """Main entry point of the PERCEPTION stage."""
    clean = normalize(text)
    resolved_intent = intent or classify_intent(clean)
    resolved_type = scenario_type or classify_scenario(clean)
    return Percept(
        text=text or "",
        normalized=clean,
        intent=resolved_intent,
        scenario_type=resolved_type,
        scenario_label=SCENARIO_TYPES.get(resolved_type, SCENARIO_TYPES["general"])["label"],
        options=extract_options(clean),
        facets=detect_facets(clean),
        urgency=estimate_urgency(clean),
        keywords=sorted(content_tokens(clean))[:12],
    )


def suggested_options(scenario_type: str) -> list[str]:
    meta = SCENARIO_TYPES.get(scenario_type, SCENARIO_TYPES["general"])
    return list(meta["suggested"])


def scenario_options_for_ui() -> list[tuple[str, str]]:
    """[(key, label)] for selectboxes."""
    return [(key, meta["label"]) for key, meta in SCENARIO_TYPES.items()]


# ---------------------------------------------------------------------------
# Ready-made demonstration scenarios (clearly labelled as examples)
# ---------------------------------------------------------------------------
EXAMPLE_SCENARIOS: list[dict] = [
    {
        "title": "Study vs. party tonight",
        "type": "study",
        "text": "My friends invited me to a party tonight, but my exam is in three days and I have two chapters left to revise.",
        "options": ["Attend the party", "Stay home and revise", "Go for an hour, then come back and study"],
        "urgency": 0.8,
    },
    {
        "title": "Two career tracks",
        "type": "career",
        "text": "I have two offers: a stable corporate internship with a fixed salary, or a risky early-stage startup role with equity and much more learning.",
        "options": ["Take the stable corporate internship", "Join the startup for equity and learning", "Ask both for more time and compare"],
        "urgency": 0.6,
    },
    {
        "title": "Moving abroad for a semester",
        "type": "opportunity",
        "text": "I have the chance to spend a semester abroad. It costs more money and means leaving my friends for five months, but it is a new environment and a strong learning opportunity.",
        "options": ["Go abroad for the semester", "Stay at my current university", "Defer and plan it for next year"],
        "urgency": 0.5,
    },
    {
        "title": "Handling a disagreement",
        "type": "conflict",
        "text": "My project teammate missed a deadline and I disagree with how they handled it. Confronting them might make the group awkward.",
        "options": ["Talk to them directly and calmly", "Escalate to the professor", "Adjust the plan quietly and cover the work myself"],
        "urgency": 0.7,
    },
    {
        "title": "Exam-week time management",
        "type": "time",
        "text": "Two assignments and one exam are due in the same week. I cannot do all of them at full quality.",
        "options": ["Do everything with long all-night sessions", "Prioritise the exam and submit simpler assignments", "Ask for an extension on one assignment"],
        "urgency": 0.9,
    },
    {
        "title": "A financial risk",
        "type": "financial",
        "text": "I could spend my savings on a new laptop for my coding projects, or keep the money as an emergency fund.",
        "options": ["Buy the laptop now", "Keep the savings as an emergency fund", "Buy a cheaper second-hand laptop"],
        "urgency": 0.4,
    },
]
