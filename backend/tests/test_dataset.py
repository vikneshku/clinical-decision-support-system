"""Validation tests for the conversational dataset (data/clinical_conversations.json)."""
import json
import os
import re

import pytest

BACKEND_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATASET_PATH = os.path.join(BACKEND_DIR, "data", "clinical_conversations.json")

ALLOWED_CATEGORIES = {
    "initial_symptoms", "symptom_duration", "symptom_progression", "severity",
    "negative_symptoms", "associated_symptoms", "emergency_warning_sign",
    "existing_conditions", "medications", "allergies", "patient_context",
    "ambiguous_answer", "clarification", "correction", "unknown_information",
    "restart", "completion", "evidence_request", "advice_seeking",
    "result_explanation",
}

MIN_SCENARIOS = 100


@pytest.fixture(scope="module")
def dataset():
    with open(DATASET_PATH, encoding="utf-8") as handle:
        return json.load(handle)


def test_dataset_size(dataset):
    assert len(dataset) >= MIN_SCENARIOS


def test_ids_unique(dataset):
    ids = [entry["id"] for entry in dataset]
    assert len(ids) == len(set(ids))


def test_required_keys(dataset):
    required = {"id", "category", "intent", "user_examples", "next_question"}
    for entry in dataset:
        missing = required - set(entry)
        assert not missing, f"{entry.get('id')} is missing {sorted(missing)}"


def test_categories_known(dataset):
    unknown = {e["category"] for e in dataset} - ALLOWED_CATEGORIES
    assert not unknown, f"unknown categories: {sorted(unknown)}"


def test_categories_covered(dataset):
    present = {e["category"] for e in dataset}
    missing = ALLOWED_CATEGORIES - present
    assert not missing, f"dataset does not cover: {sorted(missing)}"


def test_examples_present_and_unique(dataset):
    seen = set()
    for entry in dataset:
        examples = entry["user_examples"]
        assert isinstance(examples, list) and examples, entry["id"]
        for example in examples:
            assert isinstance(example, str) and example.strip(), entry["id"]
            key = (entry["category"], example.strip().lower())
            assert key not in seen, f"duplicate example in {entry['category']}: {example}"
            seen.add(key)


def test_no_placeholder_text(dataset):
    pattern = re.compile(r"lorem|placeholder|todo|tbd|fixme", re.I)
    for entry in dataset:
        blob = json.dumps(entry, ensure_ascii=False)
        assert not pattern.search(blob), f"placeholder text in {entry['id']}"


def test_next_question_is_substantial(dataset):
    """Every entry must carry a usable follow-up question or acknowledgement."""
    for entry in dataset:
        question = entry.get("next_question")
        if entry["category"] == "emergency_warning_sign":
            # Emergency entries show a fixed safety message instead of a question.
            assert question is None
            assert entry.get("next_stage") == "emergency"
            continue
        if entry["category"] == "completion":
            # Completion entries terminate the flow.
            assert entry.get("next_stage"), entry["id"]
            continue
        assert isinstance(question, str) and len(question.strip()) >= 10, entry["id"]
        assert question.strip()[0].isupper(), f"{entry['id']} question is not capitalised"


def test_dataset_module_loads(dataset):
    from app.services.conversation_manager import dataset_stats

    stats = dataset_stats()
    assert stats["total"] == len(dataset)
    assert set(stats["categories"]) <= ALLOWED_CATEGORIES
