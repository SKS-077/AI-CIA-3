"""Personality scoring, retrieval, decision making, explanation and learning."""

from __future__ import annotations

import pytest

import config
from agent import learning, perception, personality_analyzer as pa, reasoning, recommendation, twin
from agent.decision_engine import simulate
from agent.memory import KnowledgeBase
from agent.perception import EXAMPLE_SCENARIOS
from database import db
from tests.conftest import SAMPLE_PROFILE

STUDY_VS_PARTY = "Should I attend a party with friends or stay home and revise for my exam?"


# ---------------------------------------------------------------------------
# Perception
# ---------------------------------------------------------------------------
def test_option_extraction_variants():
    assert perception.extract_options(STUDY_VS_PARTY) == [
        "Attend a party with friends",
        "Stay home and revise for my exam",
    ]
    between = perception.extract_options("I have to choose between taking the internship and staying at university")
    assert len(between) == 2 and "internship" in between[0].lower()
    listed = perception.extract_options("Option A: buy the laptop now\nOption B: keep the savings")
    assert listed == ["Buy the laptop now", "Keep the savings"]


def test_intent_and_scenario_classification():
    assert perception.classify_intent("Who are you?") == "identity"
    assert perception.classify_intent("What are my strongest qualities?") == "strengths"
    assert perception.classify_intent(STUDY_VS_PARTY) == "decision"
    assert perception.classify_intent("What should I prioritise today?") == "priority_today"
    assert perception.classify_scenario(STUDY_VS_PARTY) == "study"
    assert perception.classify_scenario("Should I invest my savings or keep them safe?") == "financial"


def test_facets_are_detected():
    facets = perception.detect_facets("join the startup for learning and adventure")
    assert facets.get("career", 0) > 0
    assert facets.get("learning", 0) > 0
    assert facets.get("adventure", 0) > 0


# ---------------------------------------------------------------------------
# Personality analysis
# ---------------------------------------------------------------------------
def test_personality_scores_are_transparent_and_consistent(kb):
    analysis = kb.analysis
    assert set(analysis["scores"]) == set(pa.DIMENSION_KEYS)
    for value in analysis["scores"].values():
        assert 0 <= value <= 100
    # contributions must add up to the dimension score
    for dim in pa.DIMENSIONS:
        rows = [row for row in analysis["explanations"] if row["key"] == dim["key"]]
        assert rows, f"{dim['key']} has no explanation rows"
        total = sum(row["points"] for row in rows)
        assert abs(total - analysis["scores"][dim["key"]]) <= 0.6
        assert abs(sum(row["weight"] for row in rows) - 1) <= 0.05


def test_profile_extremes_move_the_right_dimensions():
    cautious = pa.analyze({**SAMPLE_PROFILE, "risk_tolerance": 5, "planning": 95, "social_energy": 5})
    bold = pa.analyze({**SAMPLE_PROFILE, "risk_tolerance": 95, "planning": 5, "social_energy": 95})
    assert cautious["scores"]["risk_tolerance"] < bold["scores"]["risk_tolerance"]
    assert cautious["scores"]["planning"] > bold["scores"]["planning"]
    assert cautious["scores"]["extraversion"] < bold["scores"]["extraversion"]
    assert cautious["confidence"] > 0.5


def test_completeness_reflects_answered_fields():
    assert pa.completeness({}) == 0
    assert pa.completeness(SAMPLE_PROFILE) > 0.9


# ---------------------------------------------------------------------------
# Knowledge retrieval
# ---------------------------------------------------------------------------
def test_retrieval_returns_relevant_preferences(kb):
    retrieved = kb.retrieve_preferences("Should I take a risky career bet?")
    assert retrieved
    labels = [item.label for item in retrieved]
    assert any("Risk" in label or "Ambition" in label or "Priority" in label for label in labels)
    assert retrieved[0].relevance >= retrieved[-1].relevance


def test_preference_vector_responds_to_profile(kb):
    vector = kb.preference_vector()
    assert 0 <= vector["structure"] <= 1
    assert vector["structure"] > vector["spontaneity"], "high planner should prefer structure"
    assert vector["security"] > vector["spending"], "low risk tolerance should prefer security"


# ---------------------------------------------------------------------------
# Decision engine
# ---------------------------------------------------------------------------
def test_decision_prefers_the_profile_aligned_option(kb):
    result = simulate(kb, STUDY_VS_PARTY, perception.extract_options(STUDY_VS_PARTY), "study", 0.8)
    assert "revise" in result["winner"].lower()
    totals = [option["total"] for option in result["options"]]
    assert totals == sorted(totals, reverse=True)
    assert 0.2 <= result["confidence"] <= 0.95
    assert result["margin"] > 0
    assert sum(result["weights"].values()) == pytest.approx(1.0, abs=0.01)


def test_decision_requires_two_options(kb):
    with pytest.raises(ValueError):
        simulate(kb, "Only one path", ["Do the thing"], "general", 0.5)


def test_decision_explanation_is_complete(kb):
    result = simulate(kb, STUDY_VS_PARTY, perception.extract_options(STUDY_VS_PARTY), "study", 0.8)
    stages = [step["stage"] for step in result["reasoning_steps"]]
    assert stages[:5] == ["Perception", "Knowledge", "Reasoning", "Decision", "Explanation"]
    assert result["summary"]
    assert result["confidence_notes"]
    for option in result["options"]:
        assert option["notes"], "each option must carry criterion notes"
        assert option["contributions"]

    narrative = reasoning.decision_narrative(result, kb)
    assert result["winner"] in narrative
    assert "Confidence" in narrative or "confidence" in narrative


def test_decision_history_round_trip(kb):
    labels = perception.extract_options(STUDY_VS_PARTY)
    result = simulate(kb, STUDY_VS_PARTY, labels, "study", 0.8)
    payload = [{"label": item["label"], "facets": item["facets"]} for item in result["options"]]
    decision_id = db.save_decision(kb.user_id, STUDY_VS_PARTY, "study", 0.8, payload, result)
    stored = db.get_decision(decision_id, kb.user_id)
    assert stored and stored["result"]["winner"] == result["winner"]
    assert db.get_decisions(kb.user_id)[0]["chosen_label"] == result["winner"]


# ---------------------------------------------------------------------------
# Chat / twin
# ---------------------------------------------------------------------------
def test_twin_answer_uses_saved_profile(kb):
    response = twin.generate_reply(kb, "What are my strongest qualities?")
    assert response.intent == "strengths"
    assert SAMPLE_PROFILE["display_name"].split()[0] in response.text or "strongest" in response.text.lower()
    assert response.grounding, "answers must list the profile facts they used"
    assert any("Planning" in fact for fact in response.grounding)


def test_twin_simulates_and_saves_a_decision(kb):
    before = db.count_decisions(kb.user_id)
    response = twin.generate_reply(kb, STUDY_VS_PARTY)
    assert response.intent == "decision"
    assert response.used_decision is not None
    assert response.decision_id is not None
    assert db.count_decisions(kb.user_id) == before + 1
    assert "Simulation notice" in response.text


def test_twin_refuses_to_invent_when_profile_missing(user_id):
    empty = KnowledgeBase(user_id)
    response = twin.generate_reply(empty, "What would I choose?")
    assert "do not have a profile" in response.text.lower()
    assert response.used_decision is None


def test_chat_history_persists(kb):
    db.add_chat_message(kb.user_id, "user", "hello")
    db.add_chat_message(kb.user_id, "assistant", "hi", "smalltalk", {"reasoning": []})
    messages = db.get_chat_messages(kb.user_id)
    assert [m["role"] for m in messages] == ["user", "assistant"]
    assert db.count_chat(kb.user_id) == 2
    assert db.clear_chat(kb.user_id) == 2
    assert db.count_chat(kb.user_id) == 0


# ---------------------------------------------------------------------------
# Feedback + adaptive learning
# ---------------------------------------------------------------------------
def _persist(kb, scenario=STUDY_VS_PARTY):
    labels = perception.extract_options(scenario)
    result = simulate(kb, scenario, labels, "study", 0.8)
    payload = [{"label": item["label"], "facets": item["facets"]} for item in result["options"]]
    decision_id = db.save_decision(kb.user_id, scenario, "study", 0.8, payload, result)
    return decision_id, result


def test_feedback_updates_weights_and_is_stored(kb):
    decision_id, result = _persist(kb)
    before = dict(result["weights"])
    outcome = learning.apply_feedback(kb.user_id, {"id": decision_id, "result": result}, "different", "Attend a party with friends")

    assert sum(outcome["weights"].values()) == pytest.approx(1.0, abs=0.01)
    assert any(abs(outcome["changes"][key]) > 1e-4 for key in outcome["changes"])
    assert outcome["weights"] != before
    assert outcome["facets"], "facet signals should be learned from the chosen option"

    stored = db.feedback_stats(kb.user_id)
    assert stored["total"] == 1 and stored["different"] == 1
    saved_weights = db.get_preferences(kb.user_id, "criterion_weight")
    assert saved_weights.keys() == config.DEFAULT_CRITERION_WEIGHTS.keys()


def test_correct_feedback_reinforces_the_prediction(kb):
    decision_id, result = _persist(kb)
    outcome = learning.apply_feedback(kb.user_id, {"id": decision_id, "result": result}, "correct")
    assert outcome["target_option"] == result["winner"]
    assert db.feedback_stats(kb.user_id)["agreement"] == 1.0


def test_different_feedback_requires_a_valid_choice(kb):
    decision_id, result = _persist(kb)
    with pytest.raises(ValueError):
        learning.apply_feedback(kb.user_id, {"id": decision_id, "result": result}, "different")
    with pytest.raises(ValueError):
        learning.apply_feedback(kb.user_id, {"id": decision_id, "result": result}, "different", "Not an option")


def test_learning_curve_is_reconstructable(kb):
    decision_id, result = _persist(kb)
    learning.apply_feedback(kb.user_id, {"id": decision_id, "result": result}, "different", "Attend a party with friends")
    curve = learning.simulate_learning_curve(kb.user_id)
    assert len(curve) == 1
    assert abs(sum(curve[0][key] for key in config.DEFAULT_CRITERION_WEIGHTS) - 1) < 0.02


# ---------------------------------------------------------------------------
# Recommendations
# ---------------------------------------------------------------------------
def test_goal_recommendations_are_evidence_based(kb):
    items = recommendation.recommend_goals(kb, limit=5)
    assert items
    for item in items:
        assert item["title"] and item["rationale"] and item["evidence"]
        assert 0 < item["match"] <= 100
    stored = {goal["title"] for goal in db.get_goals(kb.user_id)}
    assert not (set(item["title"] for item in items) & stored), "recommendations must not duplicate saved goals"


def test_daily_focus_uses_goals_and_priorities(kb):
    focus = recommendation.daily_focus(kb, limit=3)
    assert len(focus) == 3
    assert all(item["title"] and item["why"] for item in focus)


# ---------------------------------------------------------------------------
# End-to-end example scenarios
# ---------------------------------------------------------------------------
def test_all_demo_scenarios_run(kb):
    for example in EXAMPLE_SCENARIOS:
        result = simulate(kb, example["text"], example["options"], example["type"], example["urgency"])
        assert result["winner"] in example["options"]
        assert len(result["options"]) == len(example["options"])
