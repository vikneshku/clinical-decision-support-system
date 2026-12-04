from abc import ABC, abstractmethod
from typing import Dict, Any, List, Tuple


MIN_SYMPTOMS_FOR_PREDICTION = 2

# Symptom clusters used by the demonstration strategies. Only symptoms the
# extractor can actually produce are listed here.
CLUSTERS = {
    "respiratory": {"cough", "breathing_difficulty", "fever", "wheezing", "chest_pain",
                    "sore_throat", "runny_nose", "sneezing", "fatigue"},
    "gastrointestinal": {"nausea", "vomiting", "diarrhea", "abdominal_pain", "loss_of_appetite"},
    "neurological": {"headache", "dizziness", "confusion", "neck_stiffness"},
    "urinary": {"urinary_pain", "frequent_urination", "fever"},
    "dermatological": {"rash", "itching"},
    "musculoskeletal": {"back_pain", "joint_pain", "muscle_pain"},
}


def evaluate_eligibility(symptoms: List[str], patient_context: Dict[str, Any]) -> Tuple[bool, List[str]]:
    """Decide whether the engine has enough information to produce any result.

    Returns (eligible, reasons). When not eligible the reasons explain exactly
    what is missing — they are shown to the user instead of a fabricated score.
    """
    reasons: List[str] = []
    symptom_set = set(symptoms or [])

    if len(symptom_set) == 0:
        reasons.append("No specific symptoms have been recorded yet.")
    elif len(symptom_set) < MIN_SYMPTOMS_FOR_PREDICTION:
        reasons.append(
            f"Only {len(symptom_set)} symptom recorded. At least "
            f"{MIN_SYMPTOMS_FOR_PREDICTION} distinct symptoms are needed before "
            "any condition ranking can be produced."
        )

    if symptom_set:
        matched_clusters = [
            name for name, members in CLUSTERS.items()
            if len(members & symptom_set) >= 2
        ]
        if not matched_clusters:
            reasons.append(
                "The reported symptoms do not match any of the symptom groups this "
                "prototype models (respiratory, gastrointestinal, neurological, urinary, "
                "skin, musculoskeletal)."
            )

    return (len(reasons) == 0), reasons


def matched_cluster(symptoms: List[str]) -> str:
    symptom_set = set(symptoms or [])
    best, size = "", 0
    for name, members in CLUSTERS.items():
        overlap = len(members & symptom_set)
        if overlap > size:
            best, size = name, overlap
    return best


def _uncertainty(symptoms: List[str], extra: Dict[str, Any] = None) -> Dict[str, Any]:
    uncertainty = {
        "no_lab_data": True,
        "no_imaging": True,
        "limited_history": len(symptoms) < 3,
        "heuristic_not_calibrated": True,
    }
    if extra:
        uncertainty.update(extra)
    return uncertainty


def _insufficient(result_reasons: List[str], symptoms: List[str]) -> Dict[str, Any]:
    return {
        "status": "insufficient_data",
        "possible_conditions": [],
        "contributing_features": list(symptoms or []),
        "reasons": result_reasons,
        "uncertainty": _uncertainty(symptoms or []),
        "model_info": {
            "strategy": "Not run",
            "technical_name": None,
            "status": "not_run",
            "note": "Prediction was not run because the input was insufficient.",
        },
    }


def _normalize(scores: Dict[str, float]) -> List[Dict[str, Any]]:
    """Convert raw cluster scores into a relative ranking (percentages of the total)."""
    total = sum(scores.values())
    if total <= 0:
        return []
    ordered = sorted(scores.items(), key=lambda x: x[1], reverse=True)[:5]
    return [
        {"condition": name, "score": round(value / total * 100, 1),
         "probability": round(value / total * 100, 1)}
        for name, value in ordered
    ]


def _score_note() -> str:
    return (
        "Scores are relative rankings produced by a rule-based demonstration model. "
        "They are not calibrated probabilities and have no clinically measured accuracy."
    )


class PredictionStrategy(ABC):
    """Strategy Pattern: Interface for prediction engines."""

    display_name = "Prediction strategy"
    technical_name = "PredictionStrategy"

    @abstractmethod
    def predict(self, symptoms: List[str], patient_context: Dict[str, Any]) -> Dict[str, Any]:
        pass

    @abstractmethod
    def get_name(self) -> str:
        pass

    @abstractmethod
    def get_capabilities(self) -> List[str]:
        pass

    def get_display_name(self) -> str:
        return self.display_name

    def get_technical_name(self) -> str:
        return self.technical_name

    def _guarded(self, symptoms: List[str], patient_context: Dict[str, Any]) -> Tuple[bool, Dict[str, Any]]:
        eligible, reasons = evaluate_eligibility(symptoms, patient_context)
        if not eligible:
            return False, _insufficient(reasons, symptoms)
        return True, {}

    def _finish(self, symptoms: List[str], scores: Dict[str, float],
                patient_context: Dict[str, Any], extra: Dict[str, Any] = None) -> Dict[str, Any]:
        conditions = _normalize(scores)
        if not conditions:
            return _insufficient(
                ["The reported symptoms did not produce a usable ranking."], symptoms
            )
        result = {
            "status": "ok",
            "possible_conditions": conditions,
            "contributing_features": sorted(set(symptoms or [])),
            "reasons": [
                f"{self.display_name} ranked {len(conditions)} condition(s) from "
                f"{len(sorted(set(symptoms or [])))} recorded symptom(s).",
                _score_note(),
            ],
            "score_basis": _score_note(),
            "uncertainty": _uncertainty(symptoms or []),
            "model_info": {
                "strategy": self.display_name,
                "technical_name": self.technical_name,
                "status": "demo_heuristic",
                "note": ("Rule-based demonstration model for an academic prototype. "
                         "Not clinically validated and not a diagnosis."),
            },
        }
        if extra:
            result.update(extra)
        return result


class RandomForestPredictionStrategy(PredictionStrategy):
    display_name = "Random Forest"
    technical_name = "RandomForestPredictionStrategy"

    def predict(self, symptoms: List[str], patient_context: Dict[str, Any]) -> Dict[str, Any]:
        ok, early = self._guarded(symptoms, patient_context)
        if not ok:
            return early

        s = set(symptoms)
        scores: Dict[str, float] = {}

        resp = {"cough", "breathing_difficulty", "fever", "wheezing", "chest_pain"} & s
        gi = {"nausea", "vomiting", "diarrhea", "abdominal_pain"} & s
        neuro = {"headache", "dizziness", "confusion", "neck_stiffness"} & s
        urinary = {"urinary_pain", "frequent_urination"} & s
        derm = {"rash", "itching"} & s
        msk = {"back_pain", "joint_pain", "muscle_pain"} & s

        if len(resp) >= 2:
            if "breathing_difficulty" in resp and ("fever" in resp or "cough" in resp):
                scores["Pneumonia"] = 0.6 + 0.08 * len(resp)
            if "cough" in resp and "fever" in resp:
                scores["Influenza"] = 0.4 + 0.05 * len(resp)
            if "cough" in resp:
                scores["Acute Bronchitis"] = 0.3 + 0.04 * len(resp)
            if {"runny_nose", "sneezing", "sore_throat"} & s:
                scores["Common Cold"] = 0.45 + 0.05 * len({"runny_nose", "sneezing", "sore_throat"} & s)
            if "wheezing" in resp:
                scores["Asthma Exacerbation"] = 0.35

        if len(gi) >= 2:
            scores["Gastroenteritis"] = 0.5 + 0.08 * len(gi)
            scores["Food Poisoning"] = 0.3 + 0.05 * len(gi)

        if len(neuro) >= 2:
            scores["Migraine"] = 0.4 + 0.08 * len(neuro)
            if "neck_stiffness" in s and "confusion" in s and "fever" in s:
                scores["Meningitis"] = 0.5

        if len(urinary) >= 2:
            scores["Urinary Tract Infection"] = 0.55

        if len(derm) >= 2:
            scores["Dermatitis"] = 0.5

        if len(msk) >= 2:
            scores["Musculoskeletal Strain"] = 0.5

        severity = patient_context.get("severity")
        if severity == "severe":
            scores = {k: v * 1.15 for k, v in scores.items()}
        elif severity == "mild":
            scores = {k: v * 0.9 for k, v in scores.items()}

        progression = patient_context.get("progression")
        if progression == "worsening":
            scores = {k: v * 1.1 for k, v in scores.items()}

        return self._finish(symptoms, scores, patient_context)

    def get_name(self) -> str:
        return self.technical_name

    def get_capabilities(self) -> List[str]:
        return ["structured_symptoms", "basic_risk_factors"]


class XGBoostPredictionStrategy(PredictionStrategy):
    display_name = "Gradient Boosting"
    technical_name = "XGBoostPredictionStrategy"

    def predict(self, symptoms: List[str], patient_context: Dict[str, Any]) -> Dict[str, Any]:
        ok, early = self._guarded(symptoms, patient_context)
        if not ok:
            return early

        s = set(symptoms)
        scores: Dict[str, float] = {}
        duration = patient_context.get("duration_days") or 1
        progression = patient_context.get("progression") or "stable"

        resp = {"cough", "breathing_difficulty", "fever", "wheezing", "chest_pain"} & s
        gi = {"nausea", "vomiting", "diarrhea", "abdominal_pain"} & s
        neuro = {"headache", "dizziness", "confusion", "neck_stiffness"} & s

        if len(resp) >= 2:
            base = 0.5 + 0.07 * len(resp)
            if progression == "worsening":
                base += 0.1
            if duration >= 3:
                base += 0.05
            if "breathing_difficulty" in resp and ("fever" in resp or "cough" in resp):
                scores["Pneumonia"] = base
            scores["Influenza"] = 0.35 + 0.05 * len(resp)
            scores["Acute Bronchitis"] = 0.28 + 0.04 * len(resp)
            if "wheezing" in resp:
                scores["Asthma Exacerbation"] = 0.4
            if {"runny_nose", "sneezing", "sore_throat"} & s:
                scores["Common Cold"] = 0.4

        if len(gi) >= 2:
            scores["Gastroenteritis"] = 0.55 + 0.08 * len(gi)
            scores["Food Poisoning"] = 0.32 + 0.05 * len(gi)

        if len(neuro) >= 2:
            scores["Migraine"] = 0.45 + 0.07 * len(neuro)
            if {"neck_stiffness", "confusion"} <= s and "fever" in s:
                scores["Meningitis"] = 0.55

        if {"urinary_pain", "frequent_urination"} <= s:
            scores["Urinary Tract Infection"] = 0.6

        return self._finish(symptoms, scores, patient_context, extra={
            "model_notes": [
                f"duration_days={duration}",
                f"progression={progression}",
            ]
        })

    def get_name(self) -> str:
        return self.technical_name

    def get_capabilities(self) -> List[str]:
        return ["structured_symptoms", "risk_factors", "duration_progression"]


class NeuralNetworkPredictionStrategy(PredictionStrategy):
    display_name = "Neural Network"
    technical_name = "NeuralNetworkPredictionStrategy"

    def predict(self, symptoms: List[str], patient_context: Dict[str, Any]) -> Dict[str, Any]:
        ok, early = self._guarded(symptoms, patient_context)
        if not ok:
            return early

        s = set(symptoms)
        weights = {
            "Pneumonia": 0.0, "Influenza": 0.0, "Acute Bronchitis": 0.0,
            "Common Cold": 0.0, "Gastroenteritis": 0.0, "Migraine": 0.0,
            "Urinary Tract Infection": 0.0, "Musculoskeletal Strain": 0.0,
        }
        if {"fever", "cough"} <= s or {"fever", "breathing_difficulty"} <= s:
            weights["Pneumonia"] += 0.5
            weights["Influenza"] += 0.3
        if {"cough", "fever"} <= s:
            weights["Acute Bronchitis"] += 0.25
        if {"runny_nose", "sneezing"} <= s or {"sore_throat", "sneezing"} <= s:
            weights["Common Cold"] += 0.6
        if len({"nausea", "vomiting", "diarrhea"} & s) >= 2:
            weights["Gastroenteritis"] += 0.6
        if {"headache", "dizziness"} <= s:
            weights["Migraine"] += 0.5
        if {"urinary_pain", "frequent_urination"} <= s:
            weights["Urinary Tract Infection"] += 0.6
        if len({"back_pain", "joint_pain", "muscle_pain"} & s) >= 2:
            weights["Musculoskeletal Strain"] += 0.5

        scores = {k: v for k, v in weights.items() if v > 0}
        return self._finish(symptoms, scores, patient_context, extra={
            "uncertainty": _uncertainty(symptoms, {"model_type": "neural_network_demo"}),
        })

    def get_name(self) -> str:
        return self.technical_name

    def get_capabilities(self) -> List[str]:
        return ["high_dimensional", "pattern_recognition"]


class LLMReasoningStrategy(PredictionStrategy):
    display_name = "LLM Reasoning"
    technical_name = "LLMReasoningStrategy"

    def predict(self, symptoms: List[str], patient_context: Dict[str, Any]) -> Dict[str, Any]:
        """Rule-based fallback used when input is unstructured natural language.

        No external LLM API is configured, so this strategy deliberately returns
        an insufficient-data result rather than inventing a diagnosis.
        """
        ok, early = self._guarded(symptoms, patient_context)
        if not ok:
            return early

        s = set(symptoms)
        scores: Dict[str, float] = {}
        if {"cough", "fever"} <= s or {"cough", "breathing_difficulty"} <= s:
            scores["Influenza"] = 0.45
            scores["Acute Bronchitis"] = 0.3
        if len({"nausea", "vomiting", "diarrhea"} & s) >= 2:
            scores["Gastroenteritis"] = 0.5
        if not scores:
            return _insufficient(
                ["No external language model is connected and the symptoms did not map "
                 "to a known pattern. Configure an LLM API key to enable this strategy."],
                symptoms,
            )

        return self._finish(symptoms, scores, patient_context, extra={
            "model_notes": ["No external LLM API is configured for this deployment."],
        })

    def get_name(self) -> str:
        return self.technical_name

    def get_capabilities(self) -> List[str]:
        return ["natural_language_reasoning", "flexible_input"]
