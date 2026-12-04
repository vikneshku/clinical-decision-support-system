from typing import Dict, Any, List
from .strategy import (
    PredictionStrategy,
    RandomForestPredictionStrategy,
    XGBoostPredictionStrategy,
    NeuralNetworkPredictionStrategy,
    LLMReasoningStrategy,
    evaluate_eligibility,
)


class PredictionEngineFactory:
    """Factory Pattern: Selects and creates the appropriate prediction strategy."""

    STRATEGIES = {
        "random_forest": RandomForestPredictionStrategy,
        "xgboost": XGBoostPredictionStrategy,
        "neural_network": NeuralNetworkPredictionStrategy,
        "llm_reasoning": LLMReasoningStrategy,
    }

    @classmethod
    def get_strategy(
        cls,
        risk_level: str,
        feature_availability: Dict[str, bool],
        input_complexity: str = "standard",
    ) -> PredictionStrategy:
        """Select a strategy from the measured feature availability and risk level.

        Selection rules (documented, deterministic):
        - unstructured natural-language-only input -> LLM reasoning strategy
        - >= 4 structured symptoms with duration + progression -> gradient boosting
        - >= 6 structured symptoms or high-dimensional input -> neural network
        - >= 3 structured symptoms -> random forest
        - CRITICAL/HIGH risk with any structured symptoms -> gradient boosting
          (extra context features are weighted when risk is elevated)
        - otherwise -> random forest (baseline)
        """
        has_structured = feature_availability.get("structured_symptoms", False)
        has_duration = feature_availability.get("duration_data", False)
        has_progression = feature_availability.get("progression_data", False)
        symptom_count = feature_availability.get("symptom_count", 0)
        elevated_risk = risk_level in ("HIGH", "CRITICAL")

        if input_complexity == "natural_language_only":
            return cls.STRATEGIES["llm_reasoning"]()

        if has_structured and has_duration and has_progression and symptom_count >= 4:
            return cls.STRATEGIES["xgboost"]()

        if has_structured and symptom_count >= 3 and (has_duration or has_progression) and elevated_risk:
            return cls.STRATEGIES["xgboost"]()

        if symptom_count >= 6 or input_complexity == "high_dimensional":
            return cls.STRATEGIES["neural_network"]()

        if has_structured and symptom_count >= 3:
            return cls.STRATEGIES["random_forest"]()

        return cls.STRATEGIES["random_forest"]()

    @classmethod
    def get_strategy_by_name(cls, name: str) -> PredictionStrategy:
        """Get a specific strategy by registry key or technical class name."""
        if name in cls.STRATEGIES:
            return cls.STRATEGIES[name]()
        for strategy_cls in cls.STRATEGIES.values():
            if strategy_cls.technical_name == name:
                return strategy_cls()
        raise ValueError(
            f"Unknown strategy: {name}. Available: {list(cls.STRATEGIES.keys())}"
        )

    @classmethod
    def get_selection_reason(
        cls,
        strategy: PredictionStrategy,
        risk_level: str,
        feature_availability: Dict[str, bool],
    ) -> str:
        """Explain why this strategy was selected, in plain language."""
        key = strategy.technical_name
        symptom_count = feature_availability.get("symptom_count", 0)
        has_duration = feature_availability.get("duration_data", False)
        has_progression = feature_availability.get("progression_data", False)

        reasons = {
            "XGBoostPredictionStrategy": (
                f"{symptom_count} structured symptoms with "
                f"{'duration and progression data' if has_duration and has_progression else 'additional context'}"
                f"{' and elevated risk (' + risk_level + ')' if risk_level in ('HIGH', 'CRITICAL') else ''}."
                " Gradient boosting handles this combination of features best."
            ),
            "RandomForestPredictionStrategy": (
                f"{symptom_count} structured symptoms recorded. Random forest is the "
                "baseline model for this feature set and is stable with few features."
            ),
            "NeuralNetworkPredictionStrategy": (
                f"High-dimensional input ({symptom_count} symptoms). The neural network "
                "strategy is used for broader pattern coverage."
            ),
            "LLMReasoningStrategy": (
                "Input arrived as free-form natural language without structured features. "
                "The language-reasoning strategy is used for interpretation."
            ),
        }
        return reasons.get(
            key,
            f"{strategy.display_name} selected based on the available features "
            f"({symptom_count} symptoms, risk {risk_level}).",
        )

    @classmethod
    def can_predict(cls, symptoms: List[str], patient_context: Dict[str, Any]):
        """Shared eligibility gate used by the pipeline and the API."""
        return evaluate_eligibility(symptoms, patient_context)
