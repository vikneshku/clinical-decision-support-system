"""Design-pattern layer tests: chain, factory, observer, RAG bounds."""
from app.patterns.prompt_chain import create_assessment_chain
from app.patterns.factory import PredictionEngineFactory
from app.patterns.observer import ClinicalRiskSubject, PatientAlertObserver, \
    ClinicianAlertObserver, EmergencyAlertObserver
from app.services.evidence_service import EvidenceService
from app.services.conversation_manager import PIPELINE_STAGES


EXPECTED_STAGES = ["symptom_extraction", "context_extraction", "risk_screening",
                   "prediction", "evidence_retrieval", "recommendation",
                   "safety_validation"]


def test_pipeline_runs_all_stages():
    chain = create_assessment_chain()
    result = chain.execute({
        "text": "fever and cough for 3 days, getting worse",
        "symptoms": ["fever", "cough"],
        "age": 45,
        "duration_days": 3,
        "severity": "moderate",
        "progression": "worsening",
    })
    assert result["stage_failed"] is None
    completed = result["stages_completed"]
    for stage in EXPECTED_STAGES:
        assert stage in completed, f"{stage} did not run"
    assert set(PIPELINE_STAGES) <= set(completed)


def test_pipeline_stage_order_is_fixed():
    chain = create_assessment_chain()
    names = [name for name, _ in chain.stages]
    for earlier, later in zip(EXPECTED_STAGES, EXPECTED_STAGES[1:]):
        assert names.index(earlier) < names.index(later)


def test_factory_reports_selection_reason():
    strategy = PredictionEngineFactory.get_strategy_by_name("random_forest")
    assert strategy.get_display_name() == "Random Forest"
    assert strategy.get_technical_name() == "RandomForestPredictionStrategy"
    eligible, reasons = PredictionEngineFactory.can_predict(
        ["fever", "cough"], {"duration_days": 3}
    )
    assert eligible is True
    assert reasons == []


def test_factory_blocks_insufficient_input():
    eligible, reasons = PredictionEngineFactory.can_predict([], {})
    assert eligible is False
    assert reasons


def test_observer_records_transition_without_alert_for_low():
    subject = ClinicalRiskSubject()
    subject.attach(PatientAlertObserver())
    subject.set_risk_level("LOW", "CDS-TEST")
    assert subject.get_all_notifications() == []
    assert subject.transitions[0]["risk_from"] == "NOT_ASSESSED"
    assert subject.transitions[0]["risk_to"] == "LOW"


def test_observer_fires_alerts_for_critical():
    subject = ClinicalRiskSubject()
    for observer in (PatientAlertObserver(), ClinicianAlertObserver(), EmergencyAlertObserver()):
        subject.attach(observer)
    subject.set_risk_level("CRITICAL", "CDS-TEST")
    types = {n["type"] for n in subject.get_all_notifications()}
    assert {"patient", "clinician", "emergency"} <= types


def test_evidence_scores_are_bounded_and_explained():
    service = EvidenceService()
    result = service.retrieve("fever cough breathing difficulty",
                              ["fever", "cough", "breathing_difficulty"])
    assert result["status"] == "retrieval_completed"
    for document in result["documents"]:
        assert 0 < document["retrieval_score"] <= 1
        assert document["matched_terms"]
        assert document["relevance_explanation"]
    scores = [d["retrieval_score"] for d in result["documents"]]
    assert scores == sorted(scores, reverse=True)


def test_evidence_returns_nothing_for_noise():
    service = EvidenceService()
    result = service.retrieve("qqq zzz unrelated nonsense", ["systemic"])
    assert result["status"] == "no_relevant_evidence"
    assert result["documents"] == []
