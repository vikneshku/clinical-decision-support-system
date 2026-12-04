from flask import Blueprint, request, jsonify
from ..services.recommendation_service import RecommendationService

recommendation_bp = Blueprint("recommendation", __name__)


@recommendation_bp.route("", methods=["POST"])
def generate_recommendation():
    data = request.get_json()
    if not data:
        return jsonify({"error": "Missing data"}), 400

    result = RecommendationService.generate(data)
    return jsonify(result)
