from flask import Blueprint, request, jsonify
from ..services.evidence_service import EvidenceService

evidence_bp = Blueprint("evidence", __name__)


@evidence_bp.route("/retrieve", methods=["POST"])
def retrieve_evidence():
    data = request.get_json()
    if not data:
        return jsonify({"error": "Missing data"}), 400

    query = data.get("query", "")
    symptoms = data.get("symptoms", [])
    result = EvidenceService.retrieve(query, symptoms)
    return jsonify(result)


@evidence_bp.route("/<assessment_id>", methods=["GET"])
def get_evidence(assessment_id):
    from ..patterns.repository import AssessmentRepository
    repo = AssessmentRepository()
    assessment = repo.find_by_id(assessment_id)
    if not assessment:
        return jsonify({"error": "Assessment not found"}), 404
    return jsonify(assessment.get("evidence", {}))
