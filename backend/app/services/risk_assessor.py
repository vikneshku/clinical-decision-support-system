from typing import Dict, Any, List


EMERGENCY_SYMPTOMS = {
    "breathing_difficulty": "Respiratory distress",
    "chest_pain": "Chest pain — possible cardiac or pulmonary emergency",
    "confusion": "Altered mental status",
    "neck_stiffness": "Neck stiffness — possible meningitis",
}

EMERGENCY_CATEGORIES = {
    "chest_pain_emergency": "Severe chest pain — possible cardiac emergency",
    "respiratory_distress": "Inability to breathe — respiratory emergency",
    "stroke_symptoms": "Sudden one-sided neurological symptoms — possible stroke",
    "severe_headache": "Severe headache — requires urgent evaluation",
    "loss_of_consciousness": "Loss of consciousness — emergency",
    "seizure": "Seizure activity — emergency",
    "chemical_exposure": "Chemical/poison exposure — urgent",
    "severe_bleeding": "Severe bleeding — urgent",
    "mental_health_crisis": "Mental health crisis — immediate support needed",
    "anaphylaxis": "Possible allergic reaction/anaphylaxis — emergency",
    "severe_burn": "Severe burn — urgent care needed",
    "chemical_eye_exposure": "Chemical eye exposure — urgent irrigation needed",
}

HIGH_RISK_CATEGORIES = {
    "cardiovascular": 20,
    "respiratory": 15,
    "neurological": 15,
    "urological": 10,
}


class RiskAssessor:
    """Assesses clinical risk level from symptoms and patient context."""

    @staticmethod
    def assess(symptoms: List[str], context: Dict[str, Any]) -> Dict[str, Any]:
        emergency_flags = []

        for s in symptoms:
            if s in EMERGENCY_SYMPTOMS:
                emergency_flags.append({
                    "symptom": s,
                    "description": EMERGENCY_SYMPTOMS[s],
                    "severity": "emergency",
                })

        clinical_emergencies = context.get("emergency_indicators", [])
        for ce in clinical_emergencies:
            if isinstance(ce, dict):
                emergency_flags.append({
                    "symptom": ce.get("type", "unknown"),
                    "description": ce.get("description", "Emergency detected"),
                    "severity": "emergency",
                })

        severity = context.get("severity", "moderate")
        progression = context.get("progression", "stable")
        duration = context.get("duration_days", 1)
        complaint_categories = context.get("complaint_categories", [])

        risk_score = 0.0

        for s in symptoms:
            if s in EMERGENCY_SYMPTOMS:
                risk_score += 30
            elif any(kw in s for kw in ["respiratory", "cardiovascular", "neurological"]):
                risk_score += 12
            else:
                risk_score += 5

        for cat in complaint_categories:
            risk_score += HIGH_RISK_CATEGORIES.get(cat, 3)

        if severity == "severe":
            risk_score += 20
        elif severity == "mild":
            risk_score -= 5

        if progression == "worsening":
            risk_score += 15
        elif progression == "improving":
            risk_score -= 10

        if duration and isinstance(duration, (int, float)) and duration >= 5:
            risk_score += 10

        age = context.get("age")
        if age:
            if isinstance(age, (int, float)):
                if age > 65 or age < 5:
                    risk_score += 15

        existing = context.get("existing_conditions", [])
        if existing:
            risk_score += len(existing) * 5

        triggers = context.get("triggers", [])
        if "medication_related" in str(triggers):
            risk_score += 10

        risk_score = max(0, min(100, risk_score))

        if emergency_flags:
            risk_level = "CRITICAL"
        elif risk_score >= 60:
            risk_level = "HIGH"
        elif risk_score >= 30:
            risk_level = "MODERATE"
        else:
            risk_level = "LOW"

        missing_info = []
        if not context.get("age"):
            missing_info.append("age")
        if not context.get("sex"):
            missing_info.append("sex")
        if not context.get("duration_days"):
            missing_info.append("symptom duration")

        return {
            "risk_level": risk_level,
            "risk_score": round(risk_score, 1),
            "emergency_flags": emergency_flags,
            "missing_information": missing_info,
            "assessment_factors": {
                "symptom_count": len(symptoms),
                "emergency_symptom_count": len(emergency_flags),
                "severity": severity,
                "progression": progression,
                "duration_days": duration,
                "complaint_categories": complaint_categories,
            },
        }
