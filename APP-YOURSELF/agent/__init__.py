"""The intelligent agent package for APP YOURSELF.

Agent cycle implemented across these modules:

    perception.py          PERCEPTION          text -> intent, options, facets
    memory.py              KNOWLEDGE BASE      profile, scores, weights, goals
    memory.py              RETRIEVAL           retrieve_preferences()
    reasoning.py           REASONING           grounded answer composition
    decision_engine.py     DECISION            weighted multi-criteria scoring
    learning.py            LEARNING            feedback -> weight updates
    recommendation.py      RECOMMENDATION      goals + daily focus
    personality_analyzer.py ANALYSIS           transparent dimension scoring
    twin.py                ACTION              one full agent turn
    llm.py                 OPTIONAL            Gemini narrative layer
    knowledge.py           ONTOLOGY            facet vocabulary and lexicons
"""

__all__ = [
    "knowledge",
    "perception",
    "memory",
    "personality_analyzer",
    "decision_engine",
    "reasoning",
    "learning",
    "recommendation",
    "twin",
    "llm",
]
