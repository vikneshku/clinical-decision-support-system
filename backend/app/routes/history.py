from flask import Blueprint, request, jsonify
from ..patterns.repository import AssessmentRepository

history_bp = Blueprint("history", __name__)
assessment_repo = AssessmentRepository()


@history_bp.route("", methods=["GET"])
def get_history():
    limit = request.args.get("limit", 50, type=int)
    assessments = assessment_repo.find_all(limit)
    summary = []
    for a in assessments:
        prediction = a.get("prediction", {})
        conditions = prediction.get("possible_conditions", [])
        top_condition = conditions[0]["condition"] if conditions else "N/A"
        summary.append({
            "assessment_id": a.get("assessment_id"),
            "created_at": a.get("created_at"),
            "risk_level": a.get("risk_level"),
            "risk_score": a.get("risk_score"),
            "top_prediction": top_condition,
            "symptom_count": len(a.get("symptoms", [])),
            "status": a.get("status"),
        })
    return jsonify({"history": summary})


@history_bp.route("/<assessment_id>", methods=["GET"])
def get_assessment_detail(assessment_id):
    assessment = assessment_repo.find_by_id(assessment_id)
    if not assessment:
        return jsonify({"error": "Assessment not found"}), 404
    return jsonify(assessment)
