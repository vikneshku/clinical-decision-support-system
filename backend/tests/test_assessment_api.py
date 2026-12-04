"""API tests: prediction / evidence honesty, model naming, alerts, history."""
import pytest


def _assessment(client, **extra):
    body = {"symptoms": ["fever", "cough"], "age": 45, "duration_days": 3,
            "severity": "moderate", "progression": "worsening",
            "text": "fever and cough for 3 days, getting worse"}
    body.update(extra)
    response = client.post("/api/assessment", json=body)
    assert response.status_code == 200, response.get_json()
    return response.get_json()


def test_assessment_from_session_merges_conversation(client):
    started = client.post("/api/conversation/start", json={}).get_json()
    session_id = started["session_id"]
    for message in ["I have fever and cough", "3 days", "getting worse", "moderate",
                    "no chest pain", "45 years old"]:
        client.post("/api/conversation/message",
                    json={"session_id": session_id, "message": message})

    result = client.post("/api/assessment", json={"session_id": session_id}).get_json()
    assert result["status"] == "completed"
    symptom_ids = {s["id"] if isinstance(s, dict) else s for s in result["symptoms"]}
    assert {"fever", "cough"} <= symptom_ids
    assert result["patient_context"]["age"] == 45
    assert result["session_id"] == session_id


def test_prediction_is_labelled_as_relative_not_calibrated(client):
    result = _assessment(client)
    prediction = result["prediction"]
    assert prediction["status"] == "ok"
    assert prediction["possible_conditions"], "expected at least one condition"
    assert prediction["reasons"]
    assert "not calibrated" in prediction["score_basis"].lower()
    for condition in prediction["possible_conditions"]:
        assert "score" in condition
        assert 0 <= condition["score"] <= 100


def test_model_selection_exposes_display_and_technical_name(client):
    result = _assessment(client)
    selection = result["model_selection"]
    assert selection["display_name"] and not selection["display_name"].endswith("Strategy")
    assert selection["technical_name"].endswith(("Strategy", "Chain", "Factory")) or \
        "Strategy" in selection["technical_name"]
    assert selection["reason"]


def test_insufficient_data_does_not_invent_conditions(client):
    result = client.post("/api/prediction", json={"symptoms": ["fever"], "context": {}}).get_json()
    assert result["status"] == "insufficient_data"
    assert result["possible_conditions"] == []
    assert result["reasons"]


def test_assessment_with_one_symptom_is_honest(client):
    result = _assessment(client, symptoms=["fever"], text="I have a fever")
    prediction = result["prediction"]
    assert prediction["status"] in ("insufficient_data", "ok")
    if prediction["status"] == "insufficient_data":
        assert prediction["possible_conditions"] == []
        assert prediction["reasons"]
        assert result["safety_validation"]["validation_status"] in ("ESCALATE", "BLOCKED", "WARN", "PASS")


def test_evidence_documents_carry_retrieval_score(client):
    result = _assessment(client)
    evidence = result["evidence"]
    assert evidence["status"] == "retrieval_completed"
    for document in evidence["documents"]:
        assert document["retrieval_score"] > 0
        assert document["matched_terms"]
        assert document["relevance_explanation"]


def test_evidence_reports_when_nothing_relevant(client):
    result = client.post("/api/evidence/retrieve",
                         json={"query": "zzz unrelated", "symptoms": ["systemic"]}).get_json()
    assert result["status"] == "no_relevant_evidence"
    assert result["total_retrieved"] == 0
    assert result["documents"] == []


def test_external_delivery_is_explicitly_unconfigured(client):
    result = _assessment(client)
    assert result["external_delivery"]["configured"] is False
    assert "not configured" in result["external_delivery"]["note"].lower()
    assert "disclaimer" in result


def test_low_risk_does_not_raise_alerts(client):
    result = _assessment(
        client,
        symptoms=["rash"], text="a mild rash", severity="mild",
        progression="improving", age=28,
    )
    assert result["risk_level"] in ("LOW", "MODERATE")
    if result["risk_level"] == "LOW":
        assert result["alerts"] == []
        assert result["risk_transitions"][0]["risk_from"] == "NOT_ASSESSED"


def test_critical_risk_records_transition_and_alerts(client):
    result = _assessment(
        client,
        symptoms=["fever", "cough", "breathing_difficulty"],
        text="fever cough and difficulty breathing",
    )
    assert result["risk_level"] == "CRITICAL"
    assert result["alerts"], "critical risk should raise alerts"
    assert result["risk_transitions"][0]["risk_from"] == "NOT_ASSESSED"
    assert result["risk_transitions"][0]["risk_to"] == "CRITICAL"
    types = {a["type"] for a in result["alerts"]}
    assert {"patient", "clinician", "emergency"} <= types


def test_history_returns_top_prediction(client):
    created = _assessment(client)
    listing = client.get("/api/history?limit=25").get_json()["history"]
    match = [row for row in listing if row["assessment_id"] == created["assessment_id"]]
    assert match, "created assessment missing from history"
    assert match[0]["top_prediction"] not in ("", "N/A", None)


def test_history_detail_includes_all_tabs_data(client):
    created = _assessment(client)
    detail = client.get(f"/api/history/{created['assessment_id']}").get_json()
    for key in ("symptoms", "prediction", "evidence", "recommendation",
                "safety_validation", "alerts", "risk_transitions"):
        assert key in detail, f"{key} missing from history detail"


def test_get_assessment_returns_display_name(client):
    created = _assessment(client)
    fetched = client.get(f"/api/assessment/{created['assessment_id']}").get_json()
    assert fetched["model_selection"]["display_name"]
    assert not fetched["model_selection"]["display_name"].endswith("Strategy")


def test_prediction_strategies_expose_display_names(client):
    strategies = client.get("/api/prediction/strategies").get_json()["strategies"]
    assert len(strategies) >= 3
    for strategy in strategies:
        assert strategy["display_name"]
        assert not strategy["display_name"].endswith("Strategy")
        assert strategy["technical_name"].endswith("Strategy")


def test_missing_content_is_rejected(client):
    response = client.post("/api/assessment", json={})
    assert response.status_code == 400
