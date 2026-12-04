from flask import Blueprint, request, jsonify
import uuid
from ..patterns.prompt_chain import create_assessment_chain
from ..patterns.observer import (
    ClinicalRiskSubject,
    PatientAlertObserver,
    ClinicianAlertObserver,
    EmergencyAlertObserver,
)
from ..patterns.repository import AssessmentRepository, PatientRepository, AlertRepository
from ..services import conversation_manager as cm

assessment_bp = Blueprint("assessment", __name__)
assessment_repo = AssessmentRepository()
patient_repo = PatientRepository()
alert_repo = AlertRepository()

DISCLAIMER = "This is a decision-support assessment, not a confirmed diagnosis."
EXTERNAL_DELIVERY = {
    "configured": False,
    "note": ("SMS, email and emergency-service notifications are not configured. "
             "Alerts are recorded internally only."),
}


def _display_name_for(technical_name):
    from ..patterns.factory import PredictionEngineFactory
    if not technical_name:
        return None
    for strategy_cls in PredictionEngineFactory.STRATEGIES.values():
        if strategy_cls.technical_name == technical_name:
            return strategy_cls.display_name
    return technical_name


def _collect_payload(data):
    """Merge explicit request fields over anything derived from the conversation."""
    session_id = data.get("session_id")
    payload = {}
    if session_id:
        state = cm.get_session(session_id)
        if state:
            payload = cm.assessment_payload_from_state(state)

    for key in ("text", "symptoms", "age", "sex", "duration_days", "severity",
                "progression", "existing_conditions", "medications", "allergies",
                "emergency_indicators", "complaint_categories"):
        if data.get(key) is not None:
            payload[key] = data[key]

    if payload.get("text") is None:
        payload["text"] = ""
    if not payload.get("text") and payload.get("symptoms"):
        payload["text"] = " ".join(
            str(s).replace("_", " ") for s in payload["symptoms"]
        )
    payload["session_id"] = session_id
    return payload


def _has_content(payload):
    return bool(payload.get("text") or payload.get("symptoms"))


def _run_chain(payload):
    """Execute the full decision-support chain. Does not persist anything."""
    chain = create_assessment_chain()
    result = chain.execute({
        "text": payload["text"],
        "symptoms": payload.get("symptoms") or [],
        "age": payload.get("age"),
        "sex": payload.get("sex"),
        "duration_days": payload.get("duration_days"),
        "severity": payload.get("severity"),
        "progression": payload.get("progression"),
        "existing_conditions": payload.get("existing_conditions", []),
        "medications": payload.get("medications", []),
        "allergies": payload.get("allergies", []),
        "emergency_indicators": payload.get("emergency_indicators", []),
        "complaint_categories": payload.get("complaint_categories", []),
    })

    stage_outputs = result.get("stage_outputs", {})
    failed_stage = result.get("stage_failed")
    risk_data = stage_outputs.get("risk_screening", {}).get("risk_assessment", {})
    prediction_data = stage_outputs.get("prediction", {}).get("prediction", {})
    evidence_data = stage_outputs.get("evidence_retrieval", {}).get("evidence", {})
    recommendation_data = stage_outputs.get("recommendation", {}).get("recommendation", {})
    safety_data = stage_outputs.get("safety_validation", {}).get("safety_validation", {})
    model_selection = stage_outputs.get("model_selection", {})
    context_data = stage_outputs.get("context_extraction", {})
    symptom_details_list = context_data.get("symptom_details", [])
    risk_level = risk_data.get("risk_level", "LOW")

    selected_strategy_obj = model_selection.get("selected_strategy")
    if hasattr(selected_strategy_obj, "get_name"):
        technical_name = selected_strategy_obj.get_name()
        display_name = selected_strategy_obj.get_display_name()
    else:
        technical_name = str(selected_strategy_obj) if selected_strategy_obj else None
        display_name = technical_name

    # Observer pattern: risk-state transition -> observers -> notification records.
    subject = ClinicalRiskSubject()
    for observer in (PatientAlertObserver(), ClinicianAlertObserver(), EmergencyAlertObserver()):
        subject.attach(observer)
    subject.set_risk_level(risk_level, None)
    notifications = subject.get_all_notifications()

    assessment_id = f"CDS-{uuid.uuid4().hex[:8].upper()}"
    return {
        "assessment_id": assessment_id,
        "symptoms": stage_outputs.get("context_extraction", {}).get("symptom_list", []),
        "symptom_details": symptom_details_list,
        "patient_context": stage_outputs.get("context_extraction", {}).get("patient_context", {}),
        "risk_level": risk_level,
        "risk_score": risk_data.get("risk_score", 0),
        "emergency_flags": risk_data.get("emergency_flags", []),
        "prediction": prediction_data,
        "evidence": evidence_data,
        "recommendation": recommendation_data,
        "safety_validation": safety_data,
        "model_selection": model_selection,
        "technical_name": technical_name,
        "display_name": display_name,
        "selection_reason": model_selection.get("selection_reason", ""),
        "alerts": notifications,
        "risk_transitions": subject.transitions,
        "stages_completed": result.get("stages_completed", []),
        "failed_stage": failed_stage,
        "pipeline_error": stage_outputs.get(failed_stage, {}).get("error") if failed_stage else None,
    }


@assessment_bp.route("/preview", methods=["POST"])
def preview_assessment():
    """Run the pipeline on the live conversation without saving an assessment.

    Every tab reads this while the patient is still answering questions, so
    Dashboard / Prediction / Evidence / Recommendations stay consistent with
    what has been said so far.
    """
    data = request.get_json(silent=True) or {}
    payload = _collect_payload(data)

    missing_information = []
    intake_question = None
    stage_progress = {}
    if payload.get("session_id"):
        state = cm.get_session(payload["session_id"])
        if state:
            missing_information = list(state.get("missing_information") or [])
            intake_question = state.get("last_question_text")
            stage_progress = dict(state.get("stage_progress") or {})

    if not _has_content(payload):
        return jsonify({
            "preview": True,
            "status": "empty",
            "message": "No symptoms recorded yet. Tell the assistant what you are feeling.",
            "missing_information": missing_information,
            "intake_question": intake_question,
            "stage_progress": stage_progress,
        })

    outcome = _run_chain(payload)
    return jsonify({
        "preview": True,
        "status": "failed_at_" + outcome["failed_stage"] if outcome["failed_stage"] else "preview",
        "assessment_id": outcome["assessment_id"],
        "session_id": payload.get("session_id"),
        "patient": {"name": data.get("patient_name", "Anonymous Patient"),
                    "age": payload.get("age"), "sex": payload.get("sex")},
        "risk_level": outcome["risk_level"],
        "risk_score": outcome["risk_score"],
        "symptoms": outcome["symptoms"],
        "symptom_details": outcome["symptom_details"],
        "patient_context": outcome["patient_context"],
        "prediction": outcome["prediction"],
        "evidence": outcome["evidence"],
        "recommendation": outcome["recommendation"],
        "safety_validation": outcome["safety_validation"],
        "model_selection": {
            "strategy": outcome["display_name"],
            "display_name": outcome["display_name"],
            "technical_name": outcome["technical_name"],
            "reason": outcome["selection_reason"],
            "pattern": "Factory",
            "factory_class": "PredictionEngineFactory",
        },
        "alerts": outcome["alerts"],
        "risk_transitions": outcome["risk_transitions"],
        "stages_completed": outcome["stages_completed"],
        "failed_stage": outcome["failed_stage"],
        "external_delivery": EXTERNAL_DELIVERY,
        "disclaimer": DISCLAIMER,
        "missing_information": missing_information,
        "intake_question": intake_question,
        "stage_progress": stage_progress,
    })


@assessment_bp.route("", methods=["POST"])
def create_assessment():
    data = request.get_json(silent=True) or {}
    session_id = data.get("session_id")
    payload = _collect_payload(data)

    if not _has_content(payload):
        return jsonify({"error": "Missing assessment content ('text' or 'session_id')"}), 400

    patient_name = data.get("patient_name", "Anonymous Patient")
    patient = patient_repo.save(
        name=patient_name,
        age=payload.get("age"),
        sex=payload.get("sex"),
    )

    outcome = _run_chain(payload)
    assessment_id = outcome["assessment_id"]
    risk_level = outcome["risk_level"]

    for notif in outcome["alerts"]:
        alert_repo.save({
            "assessment_id": assessment_id,
            "alert_type": notif["type"],
            "risk_from": notif.get("risk_from"),
            "risk_to": notif.get("risk_to", risk_level),
            "message": notif["message"],
            "notified_patient": 1 if notif["type"] == "patient" else 0,
            "notified_clinician": 1 if notif["type"] == "clinician" else 0,
            "notified_emergency": 1 if notif["type"] == "emergency" else 0,
        })

    assessment = {
        "patient_id": patient["id"],
        "assessment_id": assessment_id,
        "symptoms": outcome["symptoms"],
        "patient_context": outcome["patient_context"],
        "risk_level": risk_level,
        "risk_score": outcome["risk_score"],
        "emergency_flags": outcome["emergency_flags"],
        "selected_strategy": outcome["technical_name"],
        "selection_reason": outcome["selection_reason"],
        "prediction": outcome["prediction"],
        "evidence": outcome["evidence"],
        "recommendation": outcome["recommendation"],
        "safety_validation": outcome["safety_validation"],
        "alerts": outcome["alerts"],
        "risk_transitions": outcome["risk_transitions"],
        "status": "completed" if not outcome["failed_stage"] else f"failed_at_{outcome['failed_stage']}",
    }

    assessment_repo.save(assessment)

    if session_id:
        cm.mark_assessment_complete(session_id, assessment_id)

    return jsonify({
        "assessment_id": assessment_id,
        "session_id": session_id,
        "patient": patient,
        "risk_level": risk_level,
        "risk_score": outcome["risk_score"],
        "symptoms": outcome["symptoms"],
        "symptom_details": outcome["symptom_details"],
        "patient_context": outcome["patient_context"],
        "prediction": outcome["prediction"],
        "evidence": outcome["evidence"],
        "recommendation": outcome["recommendation"],
        "safety_validation": outcome["safety_validation"],
        "model_selection": {
            "strategy": outcome["display_name"],
            "display_name": outcome["display_name"],
            "technical_name": outcome["technical_name"],
            "reason": outcome["selection_reason"],
            "pattern": "Factory",
            "factory_class": "PredictionEngineFactory",
        },
        "alerts": outcome["alerts"],
        "risk_transitions": outcome["risk_transitions"],
        "stages_completed": outcome["stages_completed"],
        "failed_stage": outcome["failed_stage"],
        "external_delivery": EXTERNAL_DELIVERY,
        "status": assessment["status"],
        "disclaimer": DISCLAIMER,
    })


@assessment_bp.route("/<assessment_id>", methods=["GET"])
def get_assessment(assessment_id):
    assessment = assessment_repo.find_by_id(assessment_id)
    if not assessment:
        return jsonify({"error": "Assessment not found"}), 404
    assessment["disclaimer"] = DISCLAIMER
    technical = assessment.get("selected_strategy")
    assessment["model_selection"] = {
        "strategy": _display_name_for(technical),
        "display_name": _display_name_for(technical),
        "technical_name": technical,
        "reason": assessment.get("selection_reason"),
        "pattern": "Factory",
        "factory_class": "PredictionEngineFactory",
    }
    from ..services.symptom_extractor import symptom_details
    assessment["symptom_details"] = symptom_details(assessment.get("symptoms") or [])
    return jsonify(assessment)
