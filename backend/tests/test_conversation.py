"""End-to-end conversation tests: state, no repeated questions, safety, corrections."""
from app.services import conversation_manager as cm


def test_opener_asks_for_symptoms(conversation):
    payload = conversation.say("Hello")
    reply = payload["reply"].lower()
    assert "symptom" in reply or "feeling" in reply
    assert payload["stage"] in ("intake", "symptom_detail", "opening")


def _drive_to_review(conversation, answers):
    """Feed answers until the bot moves to the review stage."""
    for line in answers:
        payload = conversation.say(line)
        if payload["stage"] == "review":
            return payload
    return payload


def test_happy_path_never_repeats_a_question(conversation):
    script = [
        "I have fever and cough",
        "No",                         # safety screen answered before moving on
        "Two days",
        "They are getting worse",
        "Moderately bad",
        "No chest pain",
        "I am 34 years old",
        "I have diabetes",
        "I take metformin",
        "No allergies",
    ]
    for line in script:
        conversation.say(line)

    questions = [r for r in conversation.questions if r.strip().endswith("?")]
    assert len(questions) >= 6
    lowered = [q.lower() for q in questions]
    duplicates = {q for q in lowered if lowered.count(q) > 1}
    assert not duplicates, f"repeated questions: {duplicates}"


def test_happy_path_completes_with_summary(conversation):
    final = _drive_to_review(conversation, [
        "I have fever and cough",
        "No",                         # safety screen answered
        "Two days",
        "getting worse",
        "severe",
        "no chest pain",
        "34 years old",
        "no other symptoms",
        "no known conditions",
        "no medications",
        "no allergies",
    ])

    state = conversation.state_now()
    assert state["duration_days"] == 2
    assert state["severity"] == "severe"
    assert state["progression"] == "worsening"
    assert state["age"] == 34
    assert "chest_pain" in state["negative_symptoms"]
    assert cm._is_ready(state)

    assert final["stage"] == "review"
    assert final["ready"] is True
    assert "here is what i have so far" in final["reply"].lower()
    assert "fever" in final["reply"].lower()

    questions = [r.lower() for r in conversation.questions if r.strip().endswith("?")]
    assert len(questions) == len(set(questions)), "a question was repeated in the happy path"


def test_safety_screening_asked_and_answered(conversation):
    conversation.say("I have a sore throat")
    first = conversation.replies[-1]["reply"].lower()
    assert "chest pain" in first and "breathing" in first

    conversation.say("no")
    state = conversation.state_now()
    assert state["risk_screening"]["status"] in ("screened", "completed")
    assert not state["risk_screening"].get("emergency_flags")

    # it must never be asked a second time
    safety_asks = sum(1 for r in conversation.questions if "severe chest pain" in r.lower())
    conversation.say("2 days")
    conversation.say("getting better")
    safety_asks = sum(1 for r in conversation.questions if "severe chest pain" in r.lower())
    assert safety_asks == 1


def test_emergency_phrase_flags_immediately(conversation):
    payload = conversation.say("I cannot breathe at all")
    assert payload["urgent"] is True
    assert "emergency" in payload["reply"].lower()
    assert payload["emergency"]
    assert payload["state"]["emergency"]


def test_emergency_screening_no_repeat_after_answered(conversation):
    conversation.say("I have fever")
    conversation.say("no")                       # safety answered
    safety_question_count = sum(
        1 for r in conversation.questions
        if "severe chest pain" in r.lower()
    )
    assert safety_question_count == 1


def test_ambiguous_answer_clarified_then_recorded_unknown(conversation):
    conversation.say("I've had a headache for 3 days")
    conversation.say("kind of")
    first_clarification = conversation.replies[-1]["reply"].lower()
    assert "clear answer" in first_clarification or "confirm" in first_clarification

    conversation.say("sort of")
    state = conversation.state_now()
    assert "safety_screening" in state.get("unknown_fields", [])
    questions = [r.lower() for r in conversation.questions if r.strip().endswith("?")]
    assert len(questions) == len(set(questions)), "clarification was repeated verbatim"


def test_correction_replaces_previous_symptom(conversation):
    conversation.say("I have a sore throat")
    conversation.say("no")                                  # clear safety screen
    conversation.say("actually it is my ear that hurts not my throat")

    state = conversation.state_now()
    assert "ear_pain" in state["symptoms"]
    assert "sore_throat" not in state["symptoms"]
    assert any("sore throat removed" in note.lower() for note in state["notes"])


def test_negative_symptom_recorded_not_asked_again(conversation):
    conversation.say("I have a cough")
    conversation.say("no chest pain")
    state = conversation.state_now()
    assert "chest_pain" in state["negative_symptoms"]
    assert "chest_pain" not in state["symptoms"]


def test_skip_is_not_reasked(conversation):
    conversation.say("my stomach hurts")
    conversation.say("I don't know")            # safety screen -> skipped
    conversation.say("not sure")                # duration -> skipped
    questions = [r.lower() for r in conversation.questions if r.strip().endswith("?")]
    assert len(questions) == len(set(questions))
    state = conversation.state_now()
    assert "duration" in state["skipped_fields"] or "duration" in state["unknown_fields"]


def test_restart_clears_answers(conversation):
    conversation.say("I have fever and cough")
    conversation.say("No")                # answer safety screen
    conversation.say("3 days")
    payload = conversation.say("start over")
    state = conversation.state_now()
    assert state["symptoms"] == []
    assert state["duration_days"] is None
    assert "cleared" in payload["reply"].lower()


def test_duration_severity_progression_attribute_to_correct_field(conversation):
    conversation.say("I have a headache")
    conversation.say("No")                # answer safety screen first
    conversation.say("for 3 days")
    assert conversation.state_now()["duration_days"] == 3

    conversation.say("getting worse")
    assert conversation.state_now()["progression"] == "worsening"

    conversation.say("severe")
    assert conversation.state_now()["severity"] == "severe"


def test_symptom_sentence_does_not_become_condition(conversation):
    conversation.say("I have fever and cough")
    state = conversation.state_now()
    assert "fever" not in state["existing_conditions"]
    assert "cough" not in state["existing_conditions"]
    assert set(state["symptoms"]) >= {"fever", "cough"}

    conversation.say("I have diabetes")
    assert "diabetes" in conversation.state_now()["existing_conditions"]


def test_medications_and_allergies_captured(conversation):
    conversation.say("I have a rash")
    conversation.say("no")
    conversation.say("3 days")
    conversation.say("staying the same")
    conversation.say("mild")
    conversation.say("no other symptoms")
    conversation.say("28 years old")
    conversation.say("no known conditions")
    conversation.say("I take metformin")
    state = conversation.state_now()
    assert state["medications"] == ["metformin"]

    conversation.say("allergic to penicillin")
    state = conversation.state_now()
    assert any("penicillin" in a for a in state["allergies"])


def test_missing_information_reported_when_incomplete(conversation):
    payload = conversation.say("I have a cough")
    assert payload["missing_information"]
    assert any("safety" in item or "warning" in item for item in payload["missing_information"])


def test_stage_progress_tracks_pipeline(conversation):
    conversation.say("I have fever and cough")
    progress = conversation.replies[-1]["stage_progress"]
    assert progress["symptom_extraction"] == "completed"
    assert progress["prediction"] == "pending"

    conversation.say("No")                # answer safety screen
    conversation.say("2 days")
    assert conversation.replies[-1]["stage_progress"]["context_extraction"] == "in_progress"


def test_assessment_payload_from_state(conversation):
    conversation.say("I have fever and cough")
    conversation.say("No")                # answer safety screen
    conversation.say("2 days")
    conversation.say("45 years old")
    state = conversation.state_now()
    payload = cm.assessment_payload_from_state(state)
    assert set(payload["symptoms"]) >= {"fever", "cough"}
    assert payload["duration_days"] == 2
    assert payload["age"] == 45
    assert payload["text"]


def test_session_persists_across_messages(client):
    started = client.post("/api/conversation/start", json={}).get_json()
    session_id = started["session_id"]
    client.post("/api/conversation/message",
                json={"session_id": session_id, "message": "I have fever"})

    fetched = client.get(f"/api/conversation/{session_id}").get_json()
    assert fetched["state"]["symptoms"]

    client.delete(f"/api/conversation/{session_id}")
    fetched = client.get(f"/api/conversation/{session_id}").get_json()
    assert fetched["state"]["symptoms"] == []
    assert fetched["state"]["session_id"] == session_id

    missing = client.get("/api/conversation/DOES_NOT_EXIST").get_json()
    assert missing.get("error")


def test_dataset_stats_endpoint(client):
    stats = client.get("/api/conversation/dataset/stats").get_json()
    assert stats["total"] >= 100
    assert "initial_symptoms" in stats["categories"]


# ---------------------------------------------------------------------------
# Required conversation flow: greeting → symptoms → safety → duration
# ---------------------------------------------------------------------------

def test_greeting_then_symptoms_flow(conversation):
    """The exact scenario from the requirements:
       hi → asks for symptoms
       Fever and cough → screens for warning signs
       No → asks how long symptoms have lasted
    """
    # 1. greeting
    payload = conversation.say("hi")
    reply = payload["reply"].lower()
    assert "symptom" in reply or "feeling" in reply, reply

    # greeting must NOT be recorded as a symptom or pollute answers
    state = conversation.state_now()
    assert state["symptoms"] == []
    assert "hi" not in (state.get("answers") or {}).get("symptoms", "")

    # 2. report both symptoms — both must be retained
    payload = conversation.say("Fever and cough")
    state = conversation.state_now()
    assert "fever" in state["symptoms"], state["symptoms"]
    assert "cough" in state["symptoms"], state["symptoms"]
    # both are primary — neither is mis-tagged as "associated"
    assert "cough" not in state.get("associated_symptoms", [])

    # the next question must be the safety screen
    reply = payload["reply"].lower()
    assert "chest pain" in reply or "breathing" in reply or "confusion" in reply, reply

    # 3. deny warning signs → duration question next
    payload = conversation.say("No")
    state = conversation.state_now()
    assert state["risk_screening"]["status"] in ("screened", "completed")
    assert not state.get("emergency")
    # both symptoms still present
    assert "fever" in state["symptoms"]
    assert "cough" in state["symptoms"]
    # next question is about duration
    reply = payload["reply"].lower()
    assert "how long" in reply or "duration" in reply or "when" in reply or "started" in reply, reply

    # no question was asked twice
    questions = [r.lower() for r in conversation.questions if r.strip().endswith("?")]
    assert len(questions) == len(set(questions)), f"repeated: {questions}"


def test_greeting_is_not_a_symptom(conversation):
    for greeting in ("hi", "Hello", "hey", "good morning", "Hi there"):
        payload = conversation.say(greeting)
        state = conversation.state_now()
        assert state["symptoms"] == [], f"{greeting!r} produced symptoms {state['symptoms']}"
        assert "hi" not in str(state.get("answers", {})).lower() or \
            "hi" not in str(state.get("answers", {}).get("symptoms", "")).lower()


def test_multi_symptom_input_keeps_all_and_originals(conversation):
    conversation.say("Fever and cough")
    state = conversation.state_now()
    assert set(state["symptoms"]) == {"fever", "cough"}
    # original wording preserved alongside normalized names
    originals = state.get("symptom_originals", {})
    assert "fever" in originals and "cough" in originals
    assert "Fever and cough" in originals["fever"]


def test_adding_symptom_later_does_not_delete_earlier(conversation):
    conversation.say("I have a fever")
    conversation.say("No")              # safety
    conversation.say("and also a cough")
    state = conversation.state_now()
    assert "fever" in state["symptoms"]
    assert "cough" in state["symptoms"]


def test_safety_yes_escalates_immediately(conversation):
    conversation.say("I have fever")
    payload = conversation.say("Yes")
    assert payload["urgent"] is True
    assert "emergency" in payload["reply"].lower()
    assert payload["state"]["emergency"]


def test_safety_nope_is_denial_not_done(conversation):
    """'nope' must answer the safety question, not close the interview."""
    conversation.say("I have fever")
    payload = conversation.say("nope")
    state = conversation.state_now()
    # it answered safety — not skipped/closed
    assert "safety_screening" not in state.get("skipped_fields", [])
    assert state["risk_screening"]["status"] in ("screened", "completed")
    # interview continues with the next question
    assert payload["stage"] not in ("review",)
    assert state["symptoms"] == ["fever"]


# ---------------------------------------------------------------------------
# Symptom mapping: stomach / chest / back must stay distinct
# ---------------------------------------------------------------------------

def test_stomach_pain_maps_to_abdominal_not_chest(conversation):
    conversation.say("I have stomach pain")
    state = conversation.state_now()
    assert "abdominal_pain" in state["symptoms"]
    assert "chest_pain" not in state["symptoms"]


def test_chest_pain_maps_to_chest_not_abdominal(conversation):
    conversation.say("I have chest pain")
    state = conversation.state_now()
    assert "chest_pain" in state["symptoms"]
    assert "abdominal_pain" not in state["symptoms"]


def test_back_pain_maps_to_back(conversation):
    conversation.say("I have back pain")
    state = conversation.state_now()
    assert "back_pain" in state["symptoms"]
    assert "chest_pain" not in state["symptoms"]
    assert "abdominal_pain" not in state["symptoms"]


def test_no_allergies_does_not_record_no(conversation):
    conversation.say("I have a rash")
    conversation.say("No")              # safety
    conversation.say("3 days")
    conversation.say("staying the same")
    conversation.say("mild")
    conversation.say("no other symptoms")
    conversation.say("28 years old")
    conversation.say("no known conditions")
    conversation.say("no medications")
    conversation.say("No allergies")
    state = conversation.state_now()
    assert "no" not in [a.lower() for a in state["allergies"]], state["allergies"]


def test_complaint_categories_survive_plain_answers(conversation):
    conversation.say("Fever and cough")
    cats_before = set(conversation.state_now()["complaint_categories"])
    assert cats_before  # non-empty from symptom extraction
    conversation.say("No")              # safety
    conversation.say("2 days")          # plain duration answer
    cats_after = set(conversation.state_now()["complaint_categories"])
    # "2 days" must not wipe the categories recorded from the symptoms
    assert cats_after >= (cats_before - {"general"}), (cats_before, cats_after)
