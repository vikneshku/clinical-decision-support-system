from flask import Blueprint, request, jsonify
from ..services.symptom_extractor import extract_clinical_info

symptoms_bp = Blueprint("symptoms", __name__)


@symptoms_bp.route("/extract", methods=["POST"])
def extract_symptoms():
    data = request.get_json()
    if not data or "text" not in data:
        return jsonify({"error": "Missing 'text' field"}), 400

    result = extract_clinical_info(data["text"])
    return jsonify(result)


@symptoms_bp.route("/analyze", methods=["POST"])
def analyze_conversation():
    data = request.get_json()
    if not data or "messages" not in data:
        return jsonify({"error": "Missing 'messages' field"}), 400

    messages = data["messages"]
    all_text = " ".join(
        m["content"] for m in messages if m.get("role") == "patient"
    )

    result = extract_clinical_info(all_text)

    follow_ups = result.get("follow_up_questions", [])
    next_question = follow_ups[0] if follow_ups else None

    return jsonify({
        "extraction": result,
        "missing_information": result.get("missing_information", []),
        "follow_up_questions": follow_ups,
        "next_question": next_question,
        "complaint_categories": result.get("complaint_categories", []),
        "emergency_indicators": result.get("emergency_indicators", []),
        "ready_for_assessment": len(result.get("missing_information", [])) <= 2,
    })
