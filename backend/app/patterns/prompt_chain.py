from typing import Dict, Any, List
import logging

logger = logging.getLogger(__name__)


class PromptChain:
    """Prompt Chaining Pattern: Passes structured outputs between stages."""

    def __init__(self):
        self.stages = []
        self.stage_outputs = {}

    def add_stage(self, name: str, func):
        self.stages.append((name, func))

    def execute(self, initial_input: Dict[str, Any]) -> Dict[str, Any]:
        current_input = initial_input
        self.stage_outputs = {}
        for stage_name, stage_func in self.stages:
            logger.info(f"Executing chain stage: {stage_name}")
            try:
                output = stage_func(current_input)
                self.stage_outputs[stage_name] = output
                current_input = {**current_input, **output}
            except Exception as e:
                logger.error(f"Stage {stage_name} failed: {e}")
                self.stage_outputs[stage_name] = {"error": str(e)}
                break
        return {
            "stage_outputs": self.stage_outputs,
            "final_output": current_input,
            "stages_completed": list(self.stage_outputs.keys()),
            "stage_failed": next(
                (name for name, out in self.stage_outputs.items() if isinstance(out, dict) and "error" in out),
                None,
            ),
        }


def create_assessment_chain() -> PromptChain:
    """Create the full clinical assessment prompt chain."""
    from ..services.symptom_extractor import (
        extract_clinical_info, symptom_label, symptom_details,
    )
    from ..services.risk_assessor import RiskAssessor
    from ..services.safety_validator import SafetyValidator
    from ..patterns.factory import PredictionEngineFactory
    from ..patterns.rag import MedicalKnowledgeRetriever
    from ..services.recommendation_service import RecommendationService

    chain = PromptChain()

    def stage_symptom_extraction(data: Dict[str, Any]) -> Dict[str, Any]:
        # Structured symptom ids collected by the conversation manager take
        # precedence; otherwise extract from the free text.
        structured = [s for s in (data.get("symptoms") or []) if isinstance(s, str)]
        if structured:
            result = extract_clinical_info(data.get("text", ""))
            result["symptom_ids"] = structured
            result["structured_symptoms"] = structured
            result["symptom_labels"] = [symptom_label(s) for s in structured]
            result["symptoms"] = [
                {"id": s, "label": symptom_label(s)} for s in structured
            ]
        else:
            result = extract_clinical_info(data.get("text", ""))
        return {"extracted_symptoms": result}

    def stage_context_extraction(data: Dict[str, Any]) -> Dict[str, Any]:
        symptoms_data = data.get("extracted_symptoms", {})
        clinical_info = symptoms_data.get("clinical_info", {})
        structured = symptoms_data.get("structured_symptoms", [])
        labels = symptoms_data.get("symptom_labels") or [symptom_label(s) for s in structured]

        context = {
            "age": data.get("age"),
            "sex": data.get("sex"),
            "duration_days": data.get("duration_days"),
            "severity": data.get("severity") or clinical_info.get("severity", None),
            "progression": data.get("progression") or clinical_info.get("progression", None),
            "existing_conditions": data.get("existing_conditions", []),
            "medications": data.get("medications", []),
            "allergies": data.get("allergies", []),
            "body_locations": data.get("body_locations") or clinical_info.get("body_locations", []),
            "triggers": data.get("triggers") or clinical_info.get("triggers", []),
            "onset": clinical_info.get("onset", {}),
            "complaint_categories": data.get("complaint_categories")
            or symptoms_data.get("complaint_categories", []),
            "emergency_indicators": data.get("emergency_indicators")
            or symptoms_data.get("emergency_indicators", []),
            "negative_symptoms": data.get("negative_symptoms", []),
            "symptom_labels": labels,
        }
        return {
            "patient_context": context,
            "symptom_list": structured,
            "symptom_labels": labels,
            "symptom_details": symptom_details(structured),
        }

    def stage_risk_screening(data: Dict[str, Any]) -> Dict[str, Any]:
        result = RiskAssessor.assess(
            data.get("symptom_list", []),
            data.get("patient_context", {}),
        )
        return {"risk_assessment": result}

    def stage_model_selection(data: Dict[str, Any]) -> Dict[str, Any]:
        risk = data.get("risk_assessment", {}).get("risk_level", "LOW")
        symptoms = data.get("symptom_list", [])
        context = data.get("patient_context", {})
        feature_availability = {
            "structured_symptoms": len(symptoms) > 0,
            "duration_data": context.get("duration_days") is not None,
            "progression_data": context.get("progression") not in (None, "not_specified"),
            "symptom_count": len(symptoms),
        }
        strategy = PredictionEngineFactory.get_strategy(risk, feature_availability)
        reason = PredictionEngineFactory.get_selection_reason(
            strategy, risk, feature_availability
        )
        return {"selected_strategy": strategy, "selection_reason": reason,
                "feature_availability": feature_availability}

    def stage_prediction(data: Dict[str, Any]) -> Dict[str, Any]:
        symptoms = data.get("symptom_list", [])
        context = data.get("patient_context", {})
        eligible, reasons = PredictionEngineFactory.can_predict(symptoms, context)
        if not eligible:
            return {"prediction": {
                "status": "insufficient_data",
                "possible_conditions": [],
                "contributing_features": symptoms,
                "reasons": reasons,
                "model_info": {"strategy": "Not run", "technical_name": None,
                               "status": "not_run",
                               "note": "Prediction skipped: insufficient input."},
            }}
        strategy = data.get("selected_strategy")
        if not strategy:
            return {"prediction": {"status": "error", "possible_conditions": [],
                                   "reasons": ["No prediction strategy available."]},
                    "error": "No strategy selected"}
        result = strategy.predict(symptoms, context)
        return {"prediction": result}

    def stage_evidence_retrieval(data: Dict[str, Any]) -> Dict[str, Any]:
        retriever = MedicalKnowledgeRetriever()
        symptoms = data.get("symptom_list", [])
        labels = data.get("symptom_labels", [])
        query = ", ".join(labels[:6]) if labels else " ".join(symptoms[:6])
        result = retriever.retrieve(query, symptoms, labels)
        return {"evidence": result}

    def stage_recommendation(data: Dict[str, Any]) -> Dict[str, Any]:
        assessment_data = {
            "symptoms": data.get("symptom_list", []),
            "patient_context": data.get("patient_context", {}),
            "risk_assessment": data.get("risk_assessment", {}),
            "prediction": data.get("prediction", {}),
            "evidence": data.get("evidence", {}),
        }
        result = RecommendationService.generate(assessment_data)
        return {"recommendation": result}

    def stage_safety_validation(data: Dict[str, Any]) -> Dict[str, Any]:
        assessment_data = {
            "symptoms": data.get("symptom_list", []),
            "patient_context": data.get("patient_context", {}),
            "risk_assessment": data.get("risk_assessment", {}),
            "prediction": data.get("prediction", {}),
            "recommendation": data.get("recommendation", {}),
            "evidence": data.get("evidence", {}),
        }
        result = SafetyValidator.validate(assessment_data)
        return {"safety_validation": result}

    chain.add_stage("symptom_extraction", stage_symptom_extraction)
    chain.add_stage("context_extraction", stage_context_extraction)
    chain.add_stage("risk_screening", stage_risk_screening)
    chain.add_stage("model_selection", stage_model_selection)
    chain.add_stage("prediction", stage_prediction)
    chain.add_stage("evidence_retrieval", stage_evidence_retrieval)
    chain.add_stage("recommendation", stage_recommendation)
    chain.add_stage("safety_validation", stage_safety_validation)

    return chain
