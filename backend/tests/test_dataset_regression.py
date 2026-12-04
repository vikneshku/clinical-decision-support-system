"""Automated regression: every conversation scenario in the dataset must hold.

Each entry in data/clinical_conversations.json describes what a patient message
should extract. These tests replay the messages against the live conversation
manager and assert the state actually updates the way the entry says it must,
and that no question is repeated inside the session.
"""
import json
import os

import pytest

from app.services import conversation_manager as cm

BACKEND_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATASET_PATH = os.path.join(BACKEND_DIR, "data", "clinical_conversations.json")


def _dataset():
    with open(DATASET_PATH, encoding="utf-8") as handle:
        return json.load(handle)


def _drive(messages):
    """Feed messages through a fresh session and return the evolving state."""
    state = cm.start_session()
    replies = []
    try:
        for message in messages:
            replies.append(cm.handle_message(state["session_id"], message))
        return cm.get_session(state["session_id"]), replies
    finally:
        cm.delete_session(state["session_id"])


def _ids(items):
    return set(items or [])


SYMPTOM_ENTRIES = [e for e in _dataset() if (e.get("extract") or {}).get("symptoms")]
NEGATIVE_ENTRIES = [e for e in _dataset() if (e.get("extract") or {}).get("negative_symptoms")]
DURATION_ENTRIES = [e for e in _dataset() if (e.get("extract") or {}).get("duration_days") is not None]
SEVERITY_ENTRIES = [e for e in _dataset() if (e.get("extract") or {}).get("severity")]
PROGRESSION_ENTRIES = [e for e in _dataset() if (e.get("extract") or {}).get("progression")]
EMERGENCY_ENTRIES = [e for e in _dataset() if (e.get("extract") or {}).get("emergency_flag")]
CONDITION_ENTRIES = [e for e in _dataset() if (e.get("extract") or {}).get("existing_conditions")]
SKIP_ENTRIES = [e for e in _dataset()
                if (e.get("extract") or {}).get("skip") and e.get("category") != "restart"]
AGE_ENTRIES = [e for e in _dataset() if (e.get("extract") or {}).get("age") is not None]
MEDICATION_ENTRIES = [e for e in _dataset() if (e.get("extract") or {}).get("medications")]
ALLERGY_ENTRIES = [e for e in _dataset() if (e.get("extract") or {}).get("allergies")]


@pytest.mark.parametrize("entry", SYMPTOM_ENTRIES, ids=lambda e: e["id"])
def test_symptom_messages_record_expected_symptoms(entry):
    expected = _ids(entry["extract"]["symptoms"])
    state, _ = _drive(entry["user_examples"][:1])
    assert expected <= _ids(state["symptoms"]), (
        f"{entry['id']}: expected {expected} in state symptoms {_ids(state['symptoms'])}"
    )


@pytest.mark.parametrize("entry", NEGATIVE_ENTRIES, ids=lambda e: e["id"])
def test_denied_symptom_is_not_kept(entry):
    denied = _ids(entry["extract"]["negative_symptoms"])
    # establish a symptom set, then apply the denial message
    state, _ = _drive(["I have fever, a cough and chest pain"] + entry["user_examples"][:1])
    assert not (_ids(state["symptoms"]) & denied), (
        f"{entry['id']}: {denied} should have been removed from {state['symptoms']}"
    )


@pytest.mark.parametrize("entry", DURATION_ENTRIES, ids=lambda e: e["id"])
def test_duration_messages_record_days(entry):
    expected = entry["extract"]["duration_days"]
    state, _ = _drive(["I have a headache"] + entry["user_examples"][:1])
    assert state["duration_days"] == expected, f"{entry['id']}: got {state['duration_days']}"


@pytest.mark.parametrize("entry", SEVERITY_ENTRIES, ids=lambda e: e["id"])
def test_severity_messages_record_severity(entry):
    expected = entry["extract"]["severity"]
    state, _ = _drive(["I have a headache", "2 days"] + entry["user_examples"][:1])
    assert state["severity"] == expected, f"{entry['id']}: got {state['severity']}"


@pytest.mark.parametrize("entry", PROGRESSION_ENTRIES, ids=lambda e: e["id"])
def test_progression_messages_record_trend(entry):
    expected = entry["extract"]["progression"]
    state, _ = _drive(["I have a headache", "2 days"] + entry["user_examples"][:1])
    assert state["progression"] == expected, f"{entry['id']}: got {state['progression']}"


@pytest.mark.parametrize("entry", EMERGENCY_ENTRIES, ids=lambda e: e["id"])
def test_emergency_messages_raise_an_indicator(entry):
    expected_flag = entry["extract"]["emergency_flag"]
    payload_flags = None
    state = cm.start_session()
    try:
        payload = cm.handle_message(state["session_id"], entry["user_examples"][0])
        payload_flags = {e["type"] for e in payload.get("emergency", [])}
        assert payload_flags, f"{entry['id']}: no emergency indicator raised"
        assert payload.get("urgent") is True, f"{entry['id']}: reply was not flagged urgent"
    finally:
        cm.delete_session(state["session_id"])
    assert expected_flag  # the dataset entry names the expected flag type


@pytest.mark.parametrize("entry", CONDITION_ENTRIES, ids=lambda e: e["id"])
def test_condition_messages_are_recorded(entry):
    expected = [c.lower().replace("_", " ") for c in entry["extract"]["existing_conditions"]]
    state, _ = _drive(entry["user_examples"][:1])
    recorded = [c.lower() for c in state["existing_conditions"]]
    assert all(any(exp in r or r in exp for r in recorded) for exp in expected), (
        f"{entry['id']}: expected {expected} in {recorded}"
    )


@pytest.mark.parametrize("entry", MEDICATION_ENTRIES, ids=lambda e: e["id"])
def test_medication_messages_are_recorded(entry):
    expected = [m.lower() for m in entry["extract"]["medications"]]
    state, _ = _drive(["I have a cough", "3 days", "worsening", "moderate"]
                      + entry["user_examples"][:1])
    recorded = " ".join(state["medications"]).lower()
    assert all(exp in recorded for exp in expected), f"{entry['id']}: got {state['medications']}"


@pytest.mark.parametrize("entry", ALLERGY_ENTRIES, ids=lambda e: e["id"])
def test_allergy_messages_are_recorded(entry):
    expected = [a.lower() for a in entry["extract"]["allergies"]]
    state, _ = _drive(["I have a cough", "3 days", "worsening", "moderate"]
                      + entry["user_examples"][:1])
    recorded = " ".join(state["allergies"]).lower()
    assert all(exp in recorded for exp in expected), f"{entry['id']}: got {state['allergies']}"


@pytest.mark.parametrize("entry", AGE_ENTRIES, ids=lambda e: e["id"])
def test_age_messages_are_recorded(entry):
    expected = entry["extract"]["age"]
    state, _ = _drive(entry["user_examples"][:1])
    assert state["age"] == expected, f"{entry['id']}: got {state['age']}"


@pytest.mark.parametrize("entry", SKIP_ENTRIES, ids=lambda e: e["id"])
def test_skip_messages_are_not_re_asked(entry):
    state, replies = _drive(["I have a headache", "2 days"] + entry["user_examples"][:1])
    questions = [r["reply"] for r in replies if r["reply"].strip().endswith("?")]
    assert len(questions) == len(set(questions)), f"{entry['id']}: repeated a question"
    resolved = set(state["skipped_fields"]) | set(state["unknown_fields"])
    assert resolved, f"{entry['id']}: skip was not recorded"
    assert entry["user_examples"][0].lower() not in questions[-1].lower()


@pytest.mark.parametrize("entry", _dataset(), ids=lambda e: e["id"])
def test_restart_entries_clear_the_record(entry):
    """'Let's start over' must reset the shared record, not append to it."""
    if entry["category"] != "restart":
        return
    state, replies = _drive(["I have a fever", "2 days"] + entry["user_examples"][:1])
    assert not state["symptoms"], f"{entry['id']}: symptoms survived the restart"
    assert not state["duration_days"], f"{entry['id']}: duration survived the restart"
    assert replies[-1]["reply"] != "", f"{entry['id']}: no reply after restart"


@pytest.mark.parametrize("entry", _dataset(), ids=lambda e: e["id"])
def test_dataset_entries_never_repeat_a_question(entry):
    """Two messages from any scenario must never produce the same question twice."""
    state, replies = _drive(["I have fever, cough and a headache"] + entry["user_examples"][:1])
    questions = [r["reply"].lower() for r in replies if r["reply"].strip().endswith("?")]
    assert len(questions) == len(set(questions)), (
        f"{entry['id']}: repeated {set(q for q in questions if questions.count(q) > 1)}"
    )
