from flask import Blueprint, request, jsonify
from ..services.prediction_service import PredictionService
from ..patterns.factory import PredictionEngineFactory

prediction_bp = Blueprint("prediction", __name__)


@prediction_bp.route("", methods=["POST"])
def predict():
    data = request.get_json()
    if not data:
        return jsonify({"error": "Missing data"}), 400

    symptoms = data.get("symptoms", [])
    context = data.get("context", {})
    strategy_name = data.get("strategy")

    if strategy_name:
        try:
            strategy = PredictionEngineFactory.get_strategy_by_name(strategy_name)
        except ValueError as e:
            return jsonify({"error": str(e)}), 400
        result = strategy.predict(symptoms, context)
    else:
        result = PredictionService.predict(symptoms, context)

    result["disclaimer"] = "Prediction does not constitute a confirmed diagnosis."
    return jsonify(result)


@prediction_bp.route("/strategies", methods=["GET"])
def list_strategies():
    strategies = []
    for name, cls in PredictionEngineFactory.STRATEGIES.items():
        instance = cls()
        strategies.append({
            "name": name,
            "display_name": instance.get_display_name(),
            "technical_name": instance.get_technical_name(),
            "capabilities": instance.get_capabilities(),
        })
    return jsonify({"strategies": strategies})
