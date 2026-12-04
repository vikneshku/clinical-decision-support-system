from flask import Blueprint, request, jsonify
from ..patterns.repository import AlertRepository

alerts_bp = Blueprint("alerts", __name__)
alert_repo = AlertRepository()


@alerts_bp.route("", methods=["GET"])
def get_alerts():
    limit = request.args.get("limit", 50, type=int)
    alerts = alert_repo.find_all(limit)
    return jsonify({"alerts": alerts})


@alerts_bp.route("/<assessment_id>", methods=["GET"])
def get_assessment_alerts(assessment_id):
    alerts = alert_repo.find_by_assessment(assessment_id)
    return jsonify({"alerts": alerts})
