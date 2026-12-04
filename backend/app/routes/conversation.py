from flask import Blueprint, request, jsonify

from ..services import conversation_manager as cm

conversation_bp = Blueprint("conversation", __name__)


@conversation_bp.route("/start", methods=["POST"])
def start_conversation():
    data = request.get_json(silent=True) or {}
    session_id = data.get("session_id")
    if session_id and cm.get_session(session_id):
        state = cm.get_session(session_id)
        return jsonify(cm._payload(state, state["conversation_history"][-1]["content"]
                                   if state.get("conversation_history") else ""))
    state = cm.start_session(session_id)
    opening = state["conversation_history"][-1]["content"]
    return jsonify(cm._payload(state, opening, suggestions=[
        "Fever and cough", "Headache for 2 days", "Stomach pain"
    ]))


@conversation_bp.route("/message", methods=["POST"])
def send_message():
    data = request.get_json(silent=True) or {}
    session_id = data.get("session_id")
    text = data.get("message") or data.get("text")
    if not session_id:
        return jsonify({"error": "Missing 'session_id'"}), 400
    if not text or not str(text).strip():
        return jsonify({"error": "Missing 'message'"}), 400
    try:
        result = cm.handle_message(session_id, str(text).strip())
    except Exception as exc:  # pragma: no cover - defensive
        return jsonify({"error": f"Conversation update failed: {exc}"}), 500
    return jsonify(result)


@conversation_bp.route("/<session_id>", methods=["GET"])
def get_conversation(session_id):
    state = cm.get_session(session_id)
    if not state:
        return jsonify({"error": "Session not found"}), 404
    return jsonify(cm._payload(
        state,
        state["conversation_history"][-1]["content"] if state.get("conversation_history") else "",
        suggestions=state.get("suggestions", []),
    ))


@conversation_bp.route("/<session_id>", methods=["DELETE"])
def reset_conversation(session_id):
    cm.delete_session(session_id)
    state = cm.start_session(session_id)
    opening = state["conversation_history"][-1]["content"]
    return jsonify(cm._payload(state, opening))


@conversation_bp.route("/dataset/stats", methods=["GET"])
def dataset_stats():
    return jsonify(cm.dataset_stats())
