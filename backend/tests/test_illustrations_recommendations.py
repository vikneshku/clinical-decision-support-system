"""Symptom-to-illustration mapping and structured recommendations."""
from app.services.symptom_extractor import (
    extract_symptoms, illustration_for, symptom_details, SYMPTOM_CATALOG,
    SYMPTOM_ILLUSTRATION, ILLUSTRATION_REGIONS,
)
from app.services import image_manifest


# ---------------------------------------------------------------------------
# Mapping integrity: one symptom never becomes another
# ---------------------------------------------------------------------------

CROSS_MAP_CASES = [
    ("I have stomach pain", "abdominal_pain", "chest_pain"),
    ("stomach pain", "abdominal_pain", "chest_pain"),
    ("My stomach hurts", "abdominal_pain", "chest_pain"),
    ("pain in my abdomen", "abdominal_pain", "chest_pain"),
    ("cramping in my belly", "abdominal_pain", "chest_pain"),
    ("I have chest pain", "chest_pain", "abdominal_pain"),
    ("crushing pain in my chest", "chest_pain", "abdominal_pain"),
    ("I have a headache", "headache", "chest_pain"),
    ("my knee hurts", "joint_pain", "chest_pain"),
    ("burning when I urinate", "urinary_pain", "abdominal_pain"),
]


def test_stomach_pain_never_becomes_chest_pain():
    for text, expected, forbidden in CROSS_MAP_CASES:
        positives, _ = extract_symptoms(text)
        assert expected in positives, f"{text!r} should extract {expected}, got {positives}"
        assert forbidden not in positives, f"{text!r} wrongly also extracted {forbidden}"


def test_every_catalog_symptom_has_illustration_metadata():
    for sid in SYMPTOM_CATALOG:
        meta = illustration_for(sid)
        assert meta["body_region"], f"{sid} has no body_region"
        # image_file is either a library URL (/static/images/…) or a region SVG
        img = meta["image_file"]
        assert img.endswith(".svg") or img.startswith("/static/images/"), (
            f"{sid} image_file must be an svg or library path, got {img!r}"
        )
        if img in ILLUSTRATION_REGIONS.values():
            continue  # region fallback is valid
        assert img.startswith("/static/images/"), (
            f"{sid} maps to unknown file {img!r}"
        )


def test_known_symptoms_have_distinct_illustration_files():
    """Stomach pain and chest pain must never share an illustration file."""
    abd = illustration_for("abdominal_pain")["image_file"]
    chest = illustration_for("chest_pain")["image_file"]
    head = illustration_for("headache")["image_file"]
    cough = illustration_for("cough")["image_file"]
    back = illustration_for("back_pain")["image_file"]
    # Library images are preferred when a mapping exists
    assert abd.endswith("abdominal-pain.svg") or abd == "abdomen.svg"
    assert chest.endswith("chest-pain.svg") or chest == "chest.svg"
    assert head.endswith("headache.svg") or head == "head.svg"
    assert cough.endswith("cough.svg") or cough == "chest.svg"
    assert back.endswith("back-pain.svg") or back == "back.svg"
    # Never cross-map
    assert abd != chest
    assert head != chest


def test_library_images_prefer_downloaded_manifest():
    """Symptoms with a downloaded image resolve to /static/images/… URLs."""
    for sid, expected_suffix in [
        ("abdominal_pain", "abdominal-pain.svg"),
        ("chest_pain", "chest-pain.svg"),
        ("headache", "headache.svg"),
        ("fever", "fever.svg"),
        ("cough", "cough.svg"),
        ("back_pain", "back-pain.svg"),
    ]:
        meta = illustration_for(sid)
        assert meta["image_source"] == "library", f"{sid} should use library image"
        assert meta["image_file"].startswith("/static/images/"), meta["image_file"]
        assert meta["image_file"].endswith(expected_suffix), meta["image_file"]


def test_unknown_symptom_falls_back_to_general_not_another_symptom():
    meta = illustration_for("brand_new_symptom_xyz")
    assert meta["image_file"] == "general.svg"
    assert meta["image_source"] == "region"


def test_symptom_details_shape():
    details = symptom_details(["abdominal_pain", "cough", "not_a_symptom"])
    assert len(details) == 2, "unknown ids must be dropped, not mapped to something else"
    ids = {d["id"] for d in details}
    assert ids == {"abdominal_pain", "cough"}
    for d in details:
        for key in ("id", "label", "category", "body_region", "illustration_query", "image_file"):
            assert key in d and d[key], f"{d['id']} missing {key}"


def test_every_illustration_entry_points_at_a_real_region_file():
    for sid, entry in SYMPTOM_ILLUSTRATION.items():
        assert entry["body_region"] in ILLUSTRATION_REGIONS, f"{sid}: unknown region"
        assert entry["illustration_query"].startswith("medical illustration"), (
            f"{sid}: query should look like a medical illustration search"
        )


# ---------------------------------------------------------------------------
# Downloaded image library integrity
# ---------------------------------------------------------------------------

def test_manifest_maps_required_symptoms_to_existing_files():
    """Task-required mappings must resolve to real files on disk."""
    required = [
        "heart", "lungs", "brain", "liver", "kidneys",
        "stomach_pain", "back_pain", "chest_pain", "headache", "fever",
        "cough", "breathing_difficulty", "knee_pain", "shoulder_pain",
        "neck_pain", "rash", "wound", "fracture", "dizziness",
        "joint_pain", "muscle_pain", "stroke_warning", "dehydration",
        "allergy", "urinary_symptoms", "toothache",
    ]
    manifest = image_manifest.load_manifest()
    mappings = manifest.get("mappings") or {}
    images = manifest.get("images") or {}
    for key in required:
        assert key in mappings, f"missing mapping for {key}"
        filename = mappings[key]
        assert filename in images, f"{key} -> {filename} not in image inventory"
        assert image_manifest.image_url(filename), f"{key} -> {filename} file not on disk"


def test_stomach_pain_maps_to_abdominal_not_chest():
    manifest = image_manifest.load_manifest()
    mappings = manifest.get("mappings") or {}
    assert mappings.get("stomach_pain") == "abdominal-pain.svg"
    assert mappings.get("abdominal_pain") == "abdominal-pain.svg"
    assert mappings.get("chest_pain") == "chest-pain.svg"
    assert mappings["stomach_pain"] != mappings["chest_pain"]


def test_missing_mappings_are_logged_not_invented():
    missing = image_manifest.missing_mappings()
    assert "rabies_exposure" in missing
    assert "constipation" in missing
    # No fake file invented for rabies
    assert image_manifest.image_for_query("rabies") is None


def test_library_summary_counts():
    summary = image_manifest.library_summary()
    assert summary["total_images"] >= 40
    assert summary["mappings"] >= 50
    assert summary["missing"] >= 1


def test_search_query_resolution():
    """Free-text queries resolve to the correct distinct images."""
    heart = image_manifest.image_for_query("heart")
    liver = image_manifest.image_for_query("liver")
    cough = image_manifest.image_for_query("cough")
    stomach = image_manifest.image_for_query("stomach pain")
    back = image_manifest.image_for_query("back pain")
    chest = image_manifest.image_for_query("chest pain")
    assert heart and heart.endswith("heart.svg")
    assert liver and liver.endswith("liver.svg")
    assert cough and cough.endswith("cough.svg")
    assert stomach and stomach.endswith("abdominal-pain.svg")
    assert back and back.endswith("back-pain.svg")
    assert chest and chest.endswith("chest-pain.svg")
    assert stomach != chest


# ---------------------------------------------------------------------------
# API-level: symptom_details flows through preview and save
# ---------------------------------------------------------------------------

def test_preview_includes_symptom_details(client):
    body = client.post("/api/assessment/preview", json={
        "symptoms": ["abdominal_pain", "nausea"],
        "text": "stomach pain and nausea",
    }).get_json()
    details = body["symptom_details"]
    assert {d["id"] for d in details} == {"abdominal_pain", "nausea"}
    stomach = next(d for d in details if d["id"] == "abdominal_pain")
    # library image preferred; body_region still abdomen
    assert stomach["image_file"].endswith("abdominal-pain.svg")
    assert stomach["body_region"] == "abdomen"
    assert stomach.get("image_source") == "library"


def test_saved_assessment_includes_symptom_details(client):
    body = client.post("/api/assessment", json={
        "symptoms": ["chest_pain", "breathing_difficulty"],
        "text": "chest pain and difficulty breathing",
    }).get_json()
    details = body["symptom_details"]
    assert {d["id"] for d in details} == {"chest_pain", "breathing_difficulty"}
    chest = next(d for d in details if d["id"] == "chest_pain")
    assert chest["image_file"].endswith("chest-pain.svg")


def test_get_assessment_rebuilds_symptom_details(client):
    created = client.post("/api/assessment", json={
        "symptoms": ["headache"], "text": "headache",
    }).get_json()
    fetched = client.get(f"/api/assessment/{created['assessment_id']}").get_json()
    details = fetched["symptom_details"]
    assert details and details[0]["id"] == "headache"
    assert details[0]["image_file"].endswith("headache.svg")


# ---------------------------------------------------------------------------
# Structured recommendation output
# ---------------------------------------------------------------------------

def test_recommendation_has_all_structured_sections(client):
    body = client.post("/api/assessment", json={
        "symptoms": ["fever", "cough"],
        "text": "fever and cough for 3 days",
        "age": 30, "duration_days": 3, "severity": "moderate", "progression": "worsening",
    }).get_json()
    rec = body["recommendation"]
    for key in ("what_was_found", "what_matters", "next_steps", "why", "what_to_monitor"):
        assert key in rec, f"recommendation missing {key}"

    found = rec["what_was_found"]
    assert {s["id"] for s in found["symptoms"]} >= {"fever", "cough"}
    assert found["risk_level"] in ("LOW", "MODERATE", "HIGH", "CRITICAL")

    matters = rec["what_matters"]
    assert isinstance(matters["warning_signs"], list)
    assert isinstance(matters["missing_information"], list)
    assert isinstance(matters["uncertainty"], list)

    steps = rec["next_steps"]
    assert steps, "at least one next step is required"
    assert steps[0]["priority"] in ("emergency", "urgent", "soon", "routine", "information")
    assert steps[0]["action"] and steps[0]["timeframe"]

    why = rec["why"]
    assert why["evidence_summary"]
    assert isinstance(why["sources"], list)

    monitor = rec["what_to_monitor"]
    assert monitor["watch_for"] and monitor["seek_care_if"]
    assert monitor["reassess_timeframe"]


def test_emergency_recommendation_prioritises_immediate_care(client):
    body = client.post("/api/assessment", json={
        "symptoms": ["chest_pain", "breathing_difficulty"],
        "text": "crushing chest pain and cannot breathe",
        "emergency_indicators": [
            {"type": "chest_pain_emergency", "description": "Severe chest pain"},
        ],
    }).get_json()
    rec = body["recommendation"]
    assert rec["next_steps"][0]["priority"] == "emergency"
    assert "emergency" in rec["next_steps"][0]["action"].lower()
    assert rec["what_matters"]["warning_signs"], "warning signs must surface"
    assert any("Emergency" in n or "emergency" in n for n in rec["safety_notes"])


def test_low_risk_recommendation_is_routine_not_diagnosis(client):
    body = client.post("/api/assessment", json={
        "symptoms": ["runny_nose", "sneezing"],
        "text": "runny nose and sneezing for 2 days",
        "age": 25, "duration_days": 2, "severity": "mild", "progression": "stable",
    }).get_json()
    rec = body["recommendation"]
    assert rec["next_steps"][0]["priority"] in ("routine", "soon")
    assert "diagnos" not in rec["next_steps"][0]["action"].lower()
    # never claim a confirmed diagnosis
    assert "does not provide a confirmed diagnosis" in " ".join(rec["safety_notes"]).lower()


def test_monitoring_advice_is_symptom_specific(client):
    body = client.post("/api/assessment", json={
        "symptoms": ["headache", "neck_stiffness"],
        "text": "headache with a stiff neck",
    }).get_json()
    monitor = body["recommendation"]["what_to_monitor"]
    joined = " ".join(monitor["watch_for"] + monitor["seek_care_if"]).lower()
    assert "headache" in joined or "neck" in joined


def test_missing_information_appears_in_recommendation(client):
    # minimal data: no age, no duration — risk assessor flags these
    body = client.post("/api/assessment", json={
        "symptoms": ["cough", "fatigue"],
        "text": "cough and fatigue",
    }).get_json()
    missing = body["recommendation"]["what_matters"]["missing_information"]
    assert missing, "risk-level missing info must reach the recommendation"
    steps = body["recommendation"]["next_steps"]
    assert any(s["priority"] == "information" for s in steps), (
        "missing info should generate an information next-step"
    )
