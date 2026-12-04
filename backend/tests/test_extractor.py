"""Unit tests for symptom / duration / severity / emergency extraction."""
import pytest

from app.services.symptom_extractor import (
    extract_clinical_info,
    extract_duration_days,
    extract_symptoms,
    symptom_label,
)


@pytest.mark.parametrize("text,expected", [
    ("I have fever and cough", (["fever", "cough"], [])),
    ("no fever but cough", (["cough"], ["fever"])),
    ("I cannot breathe at all", (["breathing_difficulty"], [])),
    ("there is no chest pain", ([], ["chest_pain"])),
    ("sudden severe headache", (["headache"], [])),
    ("my stomach hurts", (["abdominal_pain"], [])),
    ("a rash that itches", (["rash", "itching"], [])),
    # mapping integrity: stomach / chest / back must stay distinct
    ("stomach pain", (["abdominal_pain"], [])),
    ("I have stomach pain", (["abdominal_pain"], [])),
    ("pain in my abdomen", (["abdominal_pain"], [])),
    ("chest pain", (["chest_pain"], [])),
    ("I have chest pain", (["chest_pain"], [])),
    ("back pain", (["back_pain"], [])),
    ("I have back pain", (["back_pain"], [])),
    # negation scope: "no cough, just fever" negates only cough
    ("actually no cough, just fever", (["fever"], ["cough"])),
])
def test_extract_symptoms(text, expected):
    positives, negatives = extract_symptoms(text)
    for sym in expected[0]:
        assert sym in positives, f"{sym} missing from {positives}"
    for sym in expected[1]:
        assert sym in negatives, f"{sym} missing from {negatives}"
    for sym in positives:
        assert sym not in negatives


@pytest.mark.parametrize("text", [
    "stomach pain", "I have stomach pain", "my stomach hurts", "pain in my abdomen",
])
def test_stomach_never_maps_to_chest(text):
    positives, _ = extract_symptoms(text)
    assert "abdominal_pain" in positives, positives
    assert "chest_pain" not in positives, positives


@pytest.mark.parametrize("text", ["chest pain", "I have chest pain", "crushing chest pain"])
def test_chest_never_maps_to_abdominal(text):
    positives, _ = extract_symptoms(text)
    assert "chest_pain" in positives, positives
    assert "abdominal_pain" not in positives, positives


@pytest.mark.parametrize("text", ["back pain", "I have back pain", "lower back pain"])
def test_back_pain_maps_correctly(text):
    positives, _ = extract_symptoms(text)
    assert "back_pain" in positives, positives
    assert "chest_pain" not in positives
    assert "abdominal_pain" not in positives


@pytest.mark.parametrize("text,expected", [
    ("for 2 days", 2),
    ("since yesterday", 1),
    ("about 48 hours", 2),
    ("a week now", 7),
    ("3 weeks", 21),
    ("it started two days ago", 2),
    ("I have had this for a month", 30),
    ("I am 34 years old", None),
    ("nothing about time", None),
])
def test_extract_duration(text, expected):
    assert extract_duration_days(text) == expected


@pytest.mark.parametrize("text,expected", [
    ("It is getting worse", "worsening"),
    ("much better now", "improving"),
    ("about the same", "stable"),
    ("no change", "stable"),
])
def test_extract_progression(text, expected):
    info = extract_clinical_info(text)
    assert info["clinical_info"]["progression"] == expected


@pytest.mark.parametrize("text", [
    "I cannot breathe at all",
    "I feel faint and confused",
    "I have passed out",
    "I am vomiting blood",
    "sudden severe headache",
])
def test_emergency_detection(text):
    info = extract_clinical_info(text)
    assert info["emergency_indicators"], f"no emergency detected for {text!r}"


def test_non_emergency_text_not_flagged():
    info = extract_clinical_info("I have a mild cough for two days")
    assert info["emergency_indicators"] == []


def test_age_not_parsed_as_duration():
    from app.services.conversation_manager import _extract_age

    assert extract_duration_days("I am 34 years old") is None
    assert _extract_age("I am 34 years old") == 34
    assert _extract_age("I'm 7") == 7


def test_negation_resets_at_conjunction():
    positives, negatives = extract_symptoms("no fever but cough")
    assert positives == ["cough"]
    assert negatives == ["fever"]


def test_symptom_labels_human_readable():
    for symptom_id in ["fever", "breathing_difficulty", "abdominal_pain"]:
        label = symptom_label(symptom_id)
        assert label and label[0].isupper()
        assert "_" not in label
