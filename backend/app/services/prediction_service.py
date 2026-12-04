from typing import Dict, Any, List
from ..patterns.factory import PredictionEngineFactory


class PredictionService:
    """Orchestrates disease prediction using Strategy + Factory patterns."""

    @staticmethod
    def predict(symptoms: List[str], context: Dict[str, Any]) -> Dict[str, Any]:
        feature_availability = {
            "structured_symptoms": len(symptoms) > 0,
            "duration_data": context.get("duration_days") is not None,
            "progression_data": context.get("progression") not in (None, "not_specified"),
            "symptom_count": len(symptoms),
        }

        risk_level = context.get("risk_level") or "MODERATE"

        strategy = PredictionEngineFactory.get_strategy(
            risk_level=risk_level,
            feature_availability=feature_availability,
        )

        eligible, reasons = PredictionEngineFactory.can_predict(symptoms, context)
        if not eligible:
            return {
                "status": "insufficient_data",
                "possible_conditions": [],
                "contributing_features": list(symptoms or []),
                "reasons": reasons,
                "model_info": {
                    "strategy": "Not run",
                    "technical_name": None,
                    "status": "not_run",
                    "note": "Prediction skipped: insufficient input.",
                },
            }

        result = strategy.predict(symptoms, context)
        result["selection_reason"] = PredictionEngineFactory.get_selection_reason(
            strategy, risk_level, feature_availability
        )
        result["selected_by"] = {
            "pattern": "Factory",
            "class": "PredictionEngineFactory",
            "note": "The factory chooses the strategy from measured feature availability.",
        }
        return result
