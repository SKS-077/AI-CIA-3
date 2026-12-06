"""MODULE 4 + 5 :: the digital twin persona and its action layer.

`generate_reply` runs one full turn of the agent cycle:

    PERCEPTION -> KNOWLEDGE RETRIEVAL -> REASONING -> DECISION -> ACTION
               -> (persist) -> (await USER FEEDBACK -> LEARNING)

The optional Gemini layer only re-voices the deterministic answer; it never
decides anything.
"""

from __future__ import annotations

import config
from agent import llm, reasoning
from agent.knowledge import facet_phrase
from agent.memory import KnowledgeBase
from agent.perception import perceive
from agent.reasoning import AgentResponse
from database import db

STARTER_PROMPTS: list[str] = [
    "What would I probably choose if I had to pick between a stable job and a risky startup?",
    "What are my strongest qualities?",
    "How would I approach a difficult decision?",
    "What kind of environment do I prefer?",
    "What motivates me?",
    "What should I prioritise today?",
]


def greeting(kb: KnowledgeBase) -> str:
    if not kb.has_profile:
        return (
            f"Hello {kb.display_name}. I do not have a profile for you yet - once you save the "
            "AI Identity Builder questionnaire I can start reasoning as you."
        )
    return (
        f"I'm your twin, {kb.display_name}. I'm built from {len(kb.scores)} personality dimensions "
        f"and a {round(kb.completeness * 100)}% complete profile. Ask me what you would choose, or paste "
        "two options and I will score them with your own weights."
    )


def starter_prompts(kb: KnowledgeBase) -> list[str]:
    prompts = list(STARTER_PROMPTS)
    if kb.scores:
        prompts.append(f"Why is my {_strongest_dimension(kb)} score so high?")
    return prompts[:6]


def _strongest_dimension(kb: KnowledgeBase) -> str:
    if not kb.scores:
        return "profile"
    key = max(kb.scores, key=lambda item: kb.scores[item])
    from agent.personality_analyzer import DIMENSION_LABELS

    return DIMENSION_LABELS.get(key, key).lower()


def generate_reply(kb: KnowledgeBase, message: str, history: list[dict] | None = None) -> AgentResponse:
    """Produce one twin reply and persist any decision it simulated."""
    percept = perceive(message)
    response = reasoning.answer_question(percept, kb)

    if llm.available():
        enhanced = llm.enhance(kb, message, response.text, history=history)
        if enhanced:
            response.text = enhanced
            response.reasoning = response.reasoning + [
                {
                    "stage": "Action",
                    "title": "Gemini narrative layer",
                    "detail": "The grounded answer was re-voiced by Gemini; no new facts were added.",
                }
            ]
            if "Simulation notice" not in response.text:
                response.text += f"\n\n_{config.SIMULATION_DISCLAIMER}_"
        else:
            response.reasoning = response.reasoning + [
                {
                    "stage": "Action",
                    "title": "Gemini fallback",
                    "detail": f"The optional API layer was skipped ({llm.status().get('last_error') or 'not available'}); "
                    "the rule-based answer was used.",
                }
            ]

    if response.used_decision:
        payload = response.used_decision
        response.decision_id = db.save_decision(
            kb.user_id,
            payload["scenario_text"],
            payload["scenario_type"],
            payload["urgency"],
            payload["options"],
            payload["result"],
        )
        response.text += (
            "\n\nThis simulation was saved to your decision history, so you can give feedback and let the "
            "weights adapt."
        )

    return response


def perception_summary(message: str) -> dict:
    percept = perceive(message)
    return {
        "intent": percept.intent,
        "scenario_type": percept.scenario_label,
        "options": percept.options,
        "facets": facet_phrase(percept.facets),
        "urgency": percept.urgency,
    }
