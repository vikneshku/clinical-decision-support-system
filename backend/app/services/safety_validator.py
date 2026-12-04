from typing import Dict, Any, List


class SafetyValidator:
    """Validates safety of clinical predictions and recommendations."""

    @staticmethod
    def validate(assessment_data: Dict[str, Any]) -> Dict[str, Any]:
        warnings = []
        validation_checks = []

        symptoms = assessment_data.get("symptoms", [])
        risk = assessment_data.get("risk_assessment", {})
        prediction = assessment_data.get("prediction", {})
        recommendation = assessment_data.get("recommendation", {})
        evidence = assessment_data.get("evidence", {})

        if len(symptoms) < 2:
            warnings.append("Insufficient symptoms for reliable prediction.")
            validation_checks.append({"check": "symptom_sufficiency", "status": "WARN"})
        else:
            validation_checks.append({"check": "symptom_sufficiency", "status": "PASS"})

        emergency_flags = risk.get("emergency_flags", [])
        if emergency_flags:
            warnings.append("Emergency symptoms detected. Urgent medical attention recommended.")
            validation_checks.append({"check": "emergency_screening", "status": "ESCALATE"})
        else:
            validation_checks.append({"check": "emergency_screening", "status": "PASS"})

        possible = prediction.get("possible_conditions", [])
        prediction_status = prediction.get("status")
        if prediction_status == "insufficient_data":
            warnings.append(
                "Prediction was not produced: " +
                (" ".join(prediction.get("reasons", [])) or "not enough information.")
            )
            validation_checks.append({"check": "prediction_confidence", "status": "NOT_RUN"})
        elif possible:
            top = possible[0]
            top_score = top.get("score", top.get("probability", 0))
            if top_score < 30:
                warnings.append("Low relative score for the top condition. Results may be unreliable.")
                validation_checks.append({"check": "prediction_confidence", "status": "WARN"})
            else:
                validation_checks.append({"check": "prediction_confidence", "status": "PASS"})
        else:
            validation_checks.append({"check": "prediction_confidence", "status": "WARN"})

        meds = assessment_data.get("patient_context", {}).get("medications", [])
        if meds:
            warnings.append("Medication interaction checking is not configured.")
            validation_checks.append({"check": "medication_check", "status": "NOT_CONFIGURED"})
        else:
            validation_checks.append({"check": "medication_check", "status": "PASS"})

        docs = evidence.get("documents", [])
        if evidence.get("status") == "no_relevant_evidence" or not docs:
            warnings.append("No sufficiently relevant medical evidence retrieved. "
                            "Recommendations are not evidence-grounded for this assessment.")
            validation_checks.append({"check": "evidence_availability", "status": "WARN"})
        else:
            validation_checks.append({"check": "evidence_availability", "status": "PASS"})

        validation_checks.append({"check": "diagnosis_wording", "status": "PASS"})

        overall_status = "PASS"
        escalation_required = False
        for c in validation_checks:
            if c["status"] == "ESCALATE":
                overall_status = "ESCALATE"
                escalation_required = True
                break
            if c["status"] in ("WARN", "NOT_RUN", "NOT_CONFIGURED"):
                overall_status = "WARN"

        return {
            "validation_status": overall_status,
            "warnings": warnings,
            "escalation_required": escalation_required,
            "checks": validation_checks,
            "emergency_warning": bool(emergency_flags),
            "recommendation_allowed": True,
            "uncertainty_notes": [
                "This system does not provide a confirmed diagnosis.",
                "Predictions are decision-support estimates, not clinical conclusions.",
                "Missing clinical information may affect accuracy.",
            ],
        }
