"""Live preview endpoint: shared draft record for every tab, without persisting."""
import json


def test_preview_reports_empty_before_any_symptoms(client):
    body = client.post("/api/assessment/preview", json={}).get_json()
    assert body["preview"] is True
    assert body["status"] == "empty"


def test_preview_never_writes_history(client):
    before = client.get("/api/history?limit=100").get_json()["history"]
    client.post("/api/assessment/preview", json={
        "symptoms": ["fever", "cough"], "age": 50, "duration_days": 2,
        "severity": "moderate", "progression": "worsening",
    })
    after = client.get("/api/history?limit=100").get_json()["history"]
    assert len(after) == len(before), "preview must not create assessment records"


def test_preview_never_creates_alerts(client):
    before = client.get("/api/alerts?limit=100").get_json()["alerts"]
    client.post("/api/assessment/preview", json={
        "symptoms": ["fever", "cough", "breaching"],
    })
    after = client.get("/api/alerts?limit=100").get_json()["alerts"]
    assert len(after) == len(before)


def test_preview_matches_saved_shape(client):
    saved = client.post("/api/assessment", json={
        "symptoms": ["fever", "cough"], "age": 40, "duration_days": 3,
        "text": "fever and cough",
    }).get_json()
    preview = client.post("/api/assessment/preview", json={
        "symptoms": ["fever", "cough"], "age": 40, "duration_days": 3,
        "text": "fever and cough",
    }).get_json()
    for key in ("risk_level", "prediction", "evidence", "recommendation",
                "safety_validation", "model_selection", "stages_completed"):
        assert key in preview, f"{key} missing from preview"
    # same inputs must produce the same clinical conclusions
    assert preview["risk_level"] == saved["risk_level"]
    assert preview["prediction"]["status"] == saved["prediction"]["status"]
    assert preview["recommendation"]["next_step"] == saved["recommendation"]["next_step"]


def test_preview_from_conversation_session(client):
    started = client.post("/api/conversation/start", json={}).get_json()
    sid = started["session_id"]
    for message in ["I have fever and cough", "3 days", "worsening", "moderate"]:
        client.post("/api/conversation/message", json={"session_id": sid, "message": message})

    preview = client.post("/api/assessment/preview", json={"session_id": sid}).get_json()
    assert preview["preview"] is True
    symptom_ids = {s["id"] if isinstance(s, dict) else s for s in preview["symptoms"]}
    assert {"fever", "cough"} <= symptom_ids
    assert preview["patient_context"]["duration_days"] == 3
    assert preview["patient_context"]["progression"] == "worsening"


def test_preview_updates_as_conversation_grows(client):
    started = client.post("/api/conversation/start", json={}).get_json()
    sid = started["session_id"]
    client.post("/api/conversation/message",
                json={"session_id": sid, "message": "I have a fever"})

    first = client.post("/api/assessment/preview", json={"session_id": sid}).get_json()
    first_count = len(first["symptoms"])

    client.post("/api/conversation/message",
                json={"session_id": sid, "message": "and now a cough too"})
    second = client.post("/api/assessment/preview", json={"session_id": sid}).get_json()
    assert len(second["symptoms"]) > first_count
    assert "symptom_extraction" in second["stages_completed"]
    assert len(second["stages_completed"]) >= len(first["stages_completed"])


def test_evidence_documents_carry_tiers(client):
    result = client.post("/api/assessment", json={
        "symptoms": ["fever", "cough", "breathing_difficulty"],
        "text": "fever cough and difficulty breathing", "age": 66,
    }).get_json()
    docs = result["evidence"]["documents"]
    assert docs
    for doc in docs:
        assert doc["relevance_tier"] in ("strong", "partial")
        assert "partial match" in doc["relevance_explanation"].lower() \
            or "strong topical match" in doc["relevance_explanation"].lower()
    assert any(d["relevance_tier"] == "strong" for d in docs), \
        "the obvious respiratory presentation should retrieve at least one strong document"
