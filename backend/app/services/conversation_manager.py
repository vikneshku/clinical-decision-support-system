"""Stateful, context-aware conversation manager for the symptom assessment interview.

Responsibilities:
- maintain structured assessment state per session
- extract new information from each user message and update state BEFORE selecting the next question
- guarantee a question is never asked twice in the same session
- run emergency screening on every message
- select the next question with a deterministic priority order

The JSON dataset (data/clinical_conversations.json) supplies intent mappings,
extraction guidance and candidate question phrasings. It never replaces runtime
state, deterministic selection or safety rules.
"""

from typing import Any, Dict, List, Optional, Tuple
from datetime import datetime
import json
import os
import re
import threading
import uuid

from ..database import get_db
from .symptom_extractor import (
    extract_clinical_info,
    extract_duration_days,
    symptom_label,
    SYMPTOM_CATALOG,
)

DATASET_PATH = os.path.join(
    os.path.dirname(os.path.dirname(os.path.dirname(__file__))),
    "data", "clinical_conversations.json",
)

_lock = threading.Lock()

# Fields the interview fills in.
FIELD_SYMPTOMS = "symptoms"
FIELD_DURATION = "duration"
FIELD_SEVERITY = "severity"
FIELD_PROGRESSION = "progression"
FIELD_ASSOCIATED = "associated_symptoms"
FIELD_SAFETY = "safety_screening"
FIELD_FEVER = "fever_check"
FIELD_LOCATION = "body_location"
FIELD_AGE = "age"
FIELD_SEX = "sex"
FIELD_CONDITIONS = "existing_conditions"
FIELD_MEDICATIONS = "medications"
FIELD_ALLERGIES = "allergies"

CORE_FIELDS = [FIELD_SYMPTOMS, FIELD_SAFETY, FIELD_DURATION, FIELD_PROGRESSION, FIELD_SEVERITY]
OPTIONAL_FIELDS = [FIELD_AGE, FIELD_SEX, FIELD_CONDITIONS, FIELD_MEDICATIONS, FIELD_ALLERGIES]

PIPELINE_STAGES = [
    "symptom_extraction",
    "context_extraction",
    "risk_screening",
    "prediction",
    "evidence_retrieval",
    "recommendation",
    "safety_validation",
]

SKIP_RE = re.compile(
    r"(?i)^\s*(?:i\s+)?(?:don'?t\s+know|do\s+not\s+know|not\s+sure|unsure|no\s+idea|"
    r"can'?t\s+remember|cannot\s+remember|"
    r"skip(?:\s+(?:it|this|that|this\s+one|that\s+one|the\s+question|ahead))?|pass|"
    r"prefer\s+not\s+to\s+say|"
    r"rather\s+not\s+(?:say|answer)|nothing\s+to\s+add|"
    r"ask\s+me\s+something\s+else|next\s+(?:question|one)|something\s+else|no|nope)\s*[.!,]?\s*$"
)

AMBIGUOUS_RE = re.compile(
    r"(?i)^\s*(?:it'?s\s+(?:ok|okay|fine|alright|good)|ok(?:ay)?|fine|alright|good|"
    r"not\s+really|i\s+guess|sort\s+of|kind\s+of|maybe|perhaps|somewhat|a\s+(?:bit|little)|"
    r"moderate(?:ly)?\s+(?:ok)|can'?t\s+complain)\s*[.!,]?\s*$"
)

CORRECTION_RE = re.compile(
    r"(?i)\b(actually|i\s+meant|wait|correction|rather|i\s+should\s+say|on\s+second\s+thought|"
    r"let\s+me\s+rephrase|make\s+that)\b"
)

RESTART_RE = re.compile(
    r"(?i)\b(start\s+(?:over|again|a\s+new)|restart|new\s+assessment|reset|begin\s+again|"
    r"clear\s+(?:this|everything|the\s+assessment))\b"
)

DONE_RE = re.compile(
    r"(?i)^\s*(?:that'?s\s+(?:it|all|everything)|i'?m\s+done|nothing\s+else|no\s+more|"
    r"thats\s+all|thats\s+everything|that\s+is\s+everything|"
    r"i\s+(?:have\s+)?nothing\s+(?:else\s+)?(?:to\s+add|more)|"
    r"i\s+(?:think\s+)?(?:that'?s\s+)?(?:all|everything))\b[^.!?]*[.!?]?\s*$"
)

# Pure social greetings with no clinical content. Matched only when the whole
# message is a greeting (optionally with a name), so "Hello, I have a fever"
# is still treated as a symptom report.
GREET_RE = re.compile(
    r"(?i)^\s*(?:"
    r"(?:hi|hello|hey|howdy|hiya|good\s+(?:morning|afternoon|evening)|"
    r"greetings|yo|hi\s+there|hello\s+there|hey\s+there)"
    r"(?:\s+(?:there|doc|doctor|friend|mate))?|"
    r"(?:i'?d\s+like\s+to\s+(?:start|begin)|let'?s\s+(?:start|begin))"
    r")\s*[.!,]?\s*$"
)

EVIDENCE_QUESTION_RE = re.compile(
    r"(?i)\b(evidence|source|sources|reference|references|citation|where\s+(?:is|are)\s+this|"
    r"how\s+(?:do|can)\s+you\s+know|based\s+on\s+what)\b"
)

RECOMMENDATION_QUESTION_RE = re.compile(
    r"(?i)\b(what\s+should\s+i\s+do|recommendation|advice|next\s+step|treatment|medicine|"
    r"medication\s+should|i)\b"
)

EXPLAIN_RESULT_RE = re.compile(
    r"(?i)\b(what\s+does\s+(?:this|it)\s+mean|explain|why\s+(?:this|did|is)|"
    r"what\s+does\s+the\s+(?:result|risk|prediction)|interpret)\b"
)

CONDITION_PHRASE_RE = re.compile(
    r"(?i)\b(?:i'?ve\s+had|i\s+(?:have|had|suffer\s+from|was\s+diagnosed\s+with)|history\s+of|"
    r"condition(?:s)?\s*(?:like|such\s+as)?)\s+([^.,;]+)"
)

CONDITION_STRICT_RE = re.compile(
    r"(?i)\b(?:history\s+of|diagnosed\s+with|suffer(?:s|ing)?\s+from|live\s+with|"
    r"conditions?\s+(?:like|such\s+as)|medical\s+history\s+of|dealing\s+with)\s+([^.,;]+)"
)

CONDITION_NEGATED_RE = re.compile(
    r"(?i)\b(?:don'?t|do\s+not|no|without|denies|denied|never)\s+(?:have\s+|got\s+)?([^.,;]+)"
)

CONDITION_LEXICON = [
    "diabetes", "type 2 diabetes", "type 1 diabetes", "high blood pressure",
    "hypertension", "asthma", "copd", "emphysema", "bronchitis", "heart disease",
    "coronary artery disease", "heart failure", "arrhythmia", "kidney disease",
    "thyroid disease", "hypothyroidism", "hyperthyroidism", "cancer", "leukemia",
    "depression", "anxiety", "bipolar disorder", "schizophrenia", "arthritis",
    "rheumatoid arthritis", "osteoarthritis", "osteoporosis", "stroke", "epilepsy",
    "seizure disorder", "liver disease", "cirrhosis", "ulcer", "gastritis",
    "acid reflux", "gerd", "sickle cell disease", "anemia", "anaemia",
    "high cholesterol", "cholesterol", "obesity", "immunocompromised",
    "hiv", "tuberculosis", "migraine", "parkinson", "alzheimer", "dementia",
    "multiple sclerosis", "lupus", "psoriasis", "eczema", "glaucoma",
    "heart attack", "underactive thyroid", "overactive thyroid",
    "blood clot", "deep vein thrombosis", "fibromyalgia", "chronic fatigue",
    "irritable bowel", "crohn", "colitis", "hepatitis", "pneumonia",
]

# Plain-language phrases mapped onto the canonical condition names above.
CONDITION_ALIASES = {
    "underactive thyroid": "hypothyroidism",
    "overactive thyroid": "hyperthyroidism",
    "heart attack": "coronary artery disease",
    "high bp": "hypertension",
    "high blood pressure": "hypertension",
    "high cholesterol": "hyperlipidemia",
    "cholesterol": "hyperlipidemia",
    "blood clot": "deep vein thrombosis",
}

# Allergen phrasing mapped onto clinical names shown to the clinician.
ALLERGEN_ALIASES = {
    "sulfa": "sulfonamides",
    "peanut": "peanuts",
    "tree nut": "tree nuts",
    "nut": "tree nuts",
}

DRUG_LEXICON = [
    "lisinopril", "ibuprofen", "metformin", "aspirin", "atorvastatin", "amoxicillin",
    "amlodipine", "omeprazole", "paracetamol", "acetaminophen", "prednisone",
    "insulin", "levothyroxine", "salbutamol", "albuterol", "cetirizine", "loratadine",
    "warfarin", "clopidogrel", "losartan", "metoprolol", "furosemide", "gabapentin",
    "sertraline", "tramadol", "codeine", "penicillin", "augmentin", "naproxen",
    "diclofenac", "simvastatin", "rosuvastatin", "hydrochlorothiazide", "gliclazide",
    "esomeprazole", "ranitidine", "diazepam", "amitriptyline", "morphine",
]

ALLERGEN_LEXICON = [
    "penicillin", "sulfa", "sulfonamide", "peanuts", "peanut", "tree nuts", "nut",
    "latex", "shellfish", "aspirin", "eggs", "milk", "dust", "pollen",
    "bee sting", "soy", "wheat", "fish", "strawberries", "cats", "dogs",
]

_SYMPTOM_WORDS = set()
for _cfg in SYMPTOM_CATALOG.values():
    for _kw in _cfg["keywords"]:
        _SYMPTOM_WORDS.update(w for w in re.findall(r"[a-z]+", _kw) if len(w) > 3)


def _unique(items: List[str]) -> List[str]:
    seen, out = set(), []
    for item in items:
        key = item.strip().lower()
        if key and key not in seen:
            seen.add(key)
            out.append(item.strip())
    return out


def _known_conditions(phrase: str) -> List[str]:
    p = phrase.lower()
    found: List[str] = []
    for c in CONDITION_LEXICON:
        if re.search(rf"\b{re.escape(c)}\b", p):
            canonical = CONDITION_ALIASES.get(c, c)
            if canonical not in found:
                found.append(canonical)
    # Drop entries that are contained in a longer entry ("diabetes" inside
    # "type 2 diabetes" is already covered by the longer name).
    return [f for f in found
            if not any(f != other and f in other for other in found)]


def _normalize_allergens(items: List[str]) -> List[str]:
    out: List[str] = []
    for item in items:
        canonical = ALLERGEN_ALIASES.get(item.lower().strip(), item.strip())
        if canonical not in out:
            out.append(canonical)
    return [a for a in out
            if not any(a != other and a.lower() in other.lower() for other in out)]


def _bare_condition_scan(text: str) -> List[str]:
    """Pick up condition names mentioned without an 'I have ...' frame.

    Patients often answer the conditions question with a bare list
    ("Type 2 diabetes and high cholesterol") or an unframed statement
    ("I've had high blood pressure for years" is handled by the phrase
    regex; "heart attack in 2019" is not).
    """
    return _known_conditions(text)


def _bare_drug_scan(text: str) -> List[str]:
    lower = text.lower()
    return [d for d in DRUG_LEXICON if re.search(rf"\b{re.escape(d)}\b", lower)]


def _bare_allergen_scan(text: str) -> List[str]:
    lower = text.lower()
    found = [a for a in ALLERGEN_LEXICON if re.search(rf"\b{re.escape(a)}\b", lower)]
    # "hives" / "allergic reaction" without an explicit allergen still counts as an allergy entry
    if re.search(r"(?i)\bhives\b|allergic\s+reaction", lower) and not found:
        return ["unspecified allergen"]
    return found


def _capture_conditions(text: str) -> Tuple[List[str], List[str]]:
    """Return (conditions to add, conditions to remove)."""
    neg = CONDITION_NEGATED_RE.search(text)
    if neg:
        found = _known_conditions(neg.group(1))
        if found:
            return [], found

    strict = CONDITION_STRICT_RE.search(text)
    if strict:
        tail = strict.group(1)
        known = _known_conditions(tail)
        return (_unique(known or _split_list(tail)), [])

    loose = CONDITION_PHRASE_RE.search(text)
    if loose:
        known = _known_conditions(loose.group(1))
        if known:
            return (known, [])

    # Bare mentions with no framing phrase ("Type 2 diabetes and high cholesterol").
    bare = _bare_condition_scan(text)
    if bare:
        return (bare, [])
    return [], []


def _capture_terms(text: str, phrase_re: re.Pattern) -> List[str]:
    """Capture free-text list terms (medications, allergies) ignoring symptom words."""
    m = phrase_re.search(text)
    if not m:
        return []
    items = _split_list(m.group(1))
    kept = []
    for item in items:
        # Drop trailing justification: "lisinopril for my blood pressure" -> "lisinopril".
        item = re.sub(r"\s+for\s+.*$", "", item).strip(" .!?,")
        if not item:
            continue
        words = [w for w in re.findall(r"[a-z]+", item.lower()) if len(w) > 3]
        if words and all(w in _SYMPTOM_WORDS for w in words):
            continue
        kept.append(item)
    return _unique(kept)


MEDICATION_PHRASE_RE = re.compile(
    r"(?i)\b(?:i'?m\s+(?:on|taking)|i'?ve\s+been\s+taking|i\s+(?:take|am\s+taking|use|am\s+on)|"
    r"currently\s+(?:on|taking)|prescribed\s+|medications?\s*(?:like|such\s+as)?)\s+([^.,;]+)"
)

ALLERGY_PHRASE_RE = re.compile(
    r"(?i)\b(?:i\s+am\s+allergic\s+to|allergic\s+to|i\s+(?:have\s+)?allergies\s+(?:to|:"
    r"?)|allergy\s+to)\s+([^.,;]+)"
)

ALLERGY_NOUN_RE = re.compile(
    r"(?i)\b([a-z][a-z ]{1,24})\s+allerg(?:y|ies)\b"
)

AGE_RE = re.compile(
    r"(?i)(?:\b(?:i'?m|i\s+am|age|aged|my\s+age\s+is)\s+(\d{1,3})\s*(?:years?\s*old)?\b|"
    r"\b(\d{1,3})\s*[-\s]?\s*year[-\s]?old\b|\baged\s+(\d{1,3})\b|"
    r"\b(\d{1,3})\s*years?\s*old\b)"
)

SEX_RE = re.compile(r"(?i)\b(i\s+am\s+(?:a\s+)?|i'?m\s+(?:a\s+)?|gender\s*:?\s*)?(male|female|man|woman|boy|girl)\b")

URGENT_CARE_RE = re.compile(r"(?i)\b(911|112|999|emergency (?:room|services|number)|ambulance)\b")


def _now() -> str:
    return datetime.now().isoformat(timespec="seconds")


def _normalize(text: str) -> str:
    return re.sub(r"[^a-z0-9 ]+", "", text.lower()).strip()


# ---------------------------------------------------------------------------
# Dataset loading (examples + candidate question phrasings)
# ---------------------------------------------------------------------------

_dataset_cache: Optional[Dict[str, Any]] = None


def load_dataset() -> Dict[str, Any]:
    global _dataset_cache
    if _dataset_cache is not None:
        return _dataset_cache
    try:
        with open(DATASET_PATH, "r", encoding="utf-8") as fh:
            entries = json.load(fh)
    except (FileNotFoundError, json.JSONDecodeError):
        entries = []
    index: Dict[str, List[Dict[str, Any]]] = {}
    example_index: Dict[str, Dict[str, Any]] = {}
    for entry in entries:
        index.setdefault(entry.get("category", "general"), []).append(entry)
        for ex in entry.get("user_examples", []):
            example_index.setdefault(_normalize(ex), entry)
    _dataset_cache = {"entries": entries, "by_category": index, "by_example": example_index}
    return _dataset_cache


def dataset_stats() -> Dict[str, Any]:
    ds = load_dataset()
    by_cat: Dict[str, int] = {}
    for e in ds["entries"]:
        by_cat[e.get("category", "general")] = by_cat.get(e.get("category", "general"), 0) + 1
    return {"total": len(ds["entries"]), "categories": by_cat}


def _dataset_extract(text: str) -> Dict[str, Any]:
    """Apply extract payloads from dataset examples that match the user message."""
    ds = load_dataset()
    entry = ds["by_example"].get(_normalize(text))
    if not entry:
        return {}
    return dict(entry.get("extract") or {})


# ---------------------------------------------------------------------------
# State
# ---------------------------------------------------------------------------

def _new_state(session_id: str) -> Dict[str, Any]:
    return {
        "session_id": session_id,
        "assessment_id": None,
        "stage": "opening",
        "symptoms": [],
        "symptom_originals": {},
        "negative_symptoms": [],
        "associated_symptoms": [],
        "body_locations": [],
        "triggers": [],
        "duration_days": None,
        "duration_text": None,
        "severity": None,
        "progression": None,
        "age": None,
        "sex": None,
        "patient_name": None,
        "existing_conditions": [],
        "medications": [],
        "allergies": [],
        "answers": {},
        "asked_questions": [],
        "asked_fields": [],
        "field_ask_counts": {},
        "unknown_fields": [],
        "skipped_fields": [],
        "missing_information": [],
        "emergency": [],
        "emergency_escalated": False,
        "clarification": None,
        "notes": [],
        "complaint_categories": [],
        "user_intent": "symptom_description",
        "last_question_field": None,
        "last_question_text": None,
        "completion_status": "in_progress",
        "risk_screening": {"status": "in_progress", "emergency_flags": []},
        "conversation_history": [],
        "created_at": _now(),
        "updated_at": _now(),
    }


def _register_question(state: Dict[str, Any], item: Dict[str, Any]) -> str:
    """Record that we asked this question and return the exact text used."""
    question = item.get("question") or ""
    if not question:
        return ""
    field = item.get("field")
    counts = state.setdefault("field_ask_counts", {})
    counts[field] = counts.get(field, 0) + 1
    state["last_question_field"] = field
    state["last_question_text"] = question
    state["asked_questions"].append(_normalize(question))
    if field and field not in state["asked_fields"]:
        state["asked_fields"].append(field)
    if item.get("stage"):
        state["stage"] = item["stage"]
    return question


def start_session(session_id: Optional[str] = None) -> Dict[str, Any]:
    session_id = session_id or f"SES-{uuid.uuid4().hex[:10].upper()}"
    state = _new_state(session_id)
    opening = _select_question(state, force_field=FIELD_SYMPTOMS)
    question = _register_question(state, opening)
    state["conversation_history"].append({
        "role": "assistant", "content": question, "timestamp": _now(),
    })
    _save(state)
    return state


def get_session(session_id: str) -> Optional[Dict[str, Any]]:
    conn = get_db()
    try:
        row = conn.execute(
            "SELECT state_json FROM conversations WHERE session_id = ?", (session_id,)
        ).fetchone()
        if not row:
            return None
        return json.loads(row["state_json"])
    finally:
        conn.close()


def delete_session(session_id: str) -> bool:
    conn = get_db()
    try:
        cur = conn.execute("DELETE FROM conversations WHERE session_id = ?", (session_id,))
        conn.commit()
        return cur.rowcount > 0
    finally:
        conn.close()


def _save(state: Dict[str, Any]) -> None:
    state["updated_at"] = _now()
    conn = get_db()
    try:
        conn.execute(
            """INSERT INTO conversations (session_id, state_json, updated_at)
               VALUES (?, ?, CURRENT_TIMESTAMP)
               ON CONFLICT(session_id) DO UPDATE SET state_json = excluded.state_json,
                                                     updated_at = CURRENT_TIMESTAMP""",
            (state["session_id"], json.dumps(state)),
        )
        conn.commit()
    finally:
        conn.close()


# ---------------------------------------------------------------------------
# Question catalog (deterministic priority selection)
# ---------------------------------------------------------------------------

def _relevant_categories(state: Dict[str, Any]) -> set:
    cats = set(state.get("complaint_categories") or [])
    for sid in state.get("symptoms", []):
        cat = SYMPTOM_CATALOG.get(sid, {}).get("category")
        if cat:
            cats.add(cat)
    return cats


def _field_resolved(state: Dict[str, Any], field: str) -> bool:
    """A field is resolved when answered, explicitly unknown, or skipped."""
    if field in state.get("unknown_fields", []) or field in state.get("skipped_fields", []):
        return True
    if field == FIELD_SYMPTOMS:
        # Free text alone never resolves this field — actual symptoms must be extracted.
        return bool(state.get("symptoms"))
    if field in state.get("answers", {}):
        return True
    if field == FIELD_DURATION:
        return state.get("duration_days") is not None
    if field == FIELD_SEVERITY:
        return state.get("severity") is not None
    if field == FIELD_PROGRESSION:
        return state.get("progression") is not None
    if field == FIELD_ASSOCIATED:
        return FIELD_ASSOCIATED in state.get("answers", {}) or FIELD_ASSOCIATED in state.get("asked_fields", [])
    if field == FIELD_SAFETY:
        return FIELD_SAFETY in state.get("answers", {}) or bool(state.get("emergency"))
    if field == FIELD_FEVER:
        return FIELD_FEVER in state.get("answers", {})
    if field == FIELD_LOCATION:
        return bool(state.get("body_locations")) or FIELD_LOCATION in state.get("answers", {})
    if field == FIELD_AGE:
        return state.get("age") is not None
    if field == FIELD_SEX:
        return state.get("sex") is not None
    if field == FIELD_CONDITIONS:
        return bool(state.get("existing_conditions")) or FIELD_CONDITIONS in state.get("answers", {})
    if field == FIELD_MEDICATIONS:
        return bool(state.get("medications")) or FIELD_MEDICATIONS in state.get("answers", {})
    if field == FIELD_ALLERGIES:
        return bool(state.get("allergies")) or FIELD_ALLERGIES in state.get("answers", {})
    return False


def _safety_done(state: Dict[str, Any]) -> bool:
    """Safety screening is done once the red-flag question has been *answered*.

    Merely asking it does not count — a mis-attributed answer (e.g. a duration
    reply consumed by the safety prompt) must not silently waive the screen.
    Emergency screening still runs on every message afterwards, so a warning
    sign reported later still escalates immediately.
    """
    if state.get("emergency"):
        return True
    if FIELD_SAFETY in state.get("answers", {}):
        return True
    if FIELD_SAFETY in state.get("skipped_fields", []) or FIELD_SAFETY in state.get("unknown_fields", []):
        return True
    return False


def _question_catalog() -> List[Dict[str, Any]]:
    return [
        {
            "id": "Q_SYMPTOMS",
            "field": FIELD_SYMPTOMS,
            "priority": 90,
            "stage": "opening",
            "question": "What symptoms are you experiencing?",
            "variants": [
                "What symptoms are you experiencing?",
                "Tell me what you have been feeling.",
                "Which symptoms brought you here today?",
            ],
            "applies": lambda s: not s["symptoms"],
            "dataset_category": "initial_symptoms",
        },
        {
            "id": "Q_SAFETY",
            "field": FIELD_SAFETY,
            "priority": 85,
            "stage": "safety_screening",
            "question": ("Are you having severe chest pain, difficulty breathing at rest, "
                         "or new confusion right now?"),
            "variants": [
                ("Are you having severe chest pain, difficulty breathing at rest, "
                 "or new confusion right now?"),
                ("Quick safety check: any chest pain, breathlessness while resting, "
                 "or confusion right now?"),
                ("Before we continue — do you have any warning signs such as chest pain "
                 "or trouble breathing at rest?"),
            ],
            "applies": lambda s: (
                bool(s["symptoms"]) and not _safety_done(s)
            ),
            "dataset_category": "emergency_warning_sign",
        },
        {
            "id": "Q_DURATION",
            "field": FIELD_DURATION,
            "priority": 40,
            "stage": "duration",
            "question": "How long have you had these symptoms?",
            "variants": [
                "How long have you had these symptoms?",
                "When did they start?",
                "How many days has this been going on?",
            ],
            "applies": lambda s: bool(s["symptoms"]) and s["duration_days"] is None,
            "dataset_category": "symptom_duration",
        },
        {
            "id": "Q_PROGRESSION",
            "field": FIELD_PROGRESSION,
            "priority": 35,
            "stage": "progression",
            "question": "Have your symptoms improved, stayed the same, or worsened?",
            "variants": [
                "Have your symptoms improved, stayed the same, or worsened?",
                "Are they getting better, worse, or about the same?",
                "Which way are they trending since they started?",
            ],
            "applies": lambda s: bool(s["symptoms"]) and s["progression"] is None,
            "dataset_category": "symptom_progression",
        },
        {
            "id": "Q_SEVERITY",
            "field": FIELD_SEVERITY,
            "priority": 30,
            "stage": "severity",
            "question": "How severe are your symptoms right now — mild, moderate, or severe?",
            "variants": [
                "How severe are your symptoms right now — mild, moderate, or severe?",
                "Would you describe this as mild, moderate, or severe?",
                "How bad is it at the moment?",
            ],
            "applies": lambda s: bool(s["symptoms"]) and s["severity"] is None,
            "dataset_category": "severity",
        },
        {
            "id": "Q_ASSOCIATED",
            "field": FIELD_ASSOCIATED,
            "priority": 25,
            "stage": "associated_symptoms",
            "question": ("Have you noticed any other symptoms alongside this — "
                         "for example fever, rash, dizziness, or pain elsewhere?"),
            "variants": [
                ("Have you noticed any other symptoms alongside this — "
                 "for example fever, rash, dizziness, or pain elsewhere?"),
                "Is anything else going on at the same time?",
                "Any other symptoms you have not mentioned yet?",
            ],
            "applies": lambda s: bool(s["symptoms"]) and not _field_resolved(s, FIELD_ASSOCIATED),
            "dataset_category": "associated_symptoms",
        },
        {
            "id": "Q_FEVER",
            "field": FIELD_FEVER,
            "priority": 24,
            "stage": "symptom_detail",
            "question": "Do you have a fever as well?",
            "variants": [
                "Do you have a fever as well?",
                "Has your temperature been raised?",
                "Are you running a fever?",
            ],
            "applies": lambda s: (
                bool(s["symptoms"])
                and "fever" not in s["symptoms"]
                and "fever" not in s["negative_symptoms"]
                and not _field_resolved(s, FIELD_FEVER)
                and bool(_relevant_categories(s) & {"respiratory", "systemic", "ent", "gastrointestinal", "urological"})
            ),
            "dataset_category": "negative_symptoms",
        },
        {
            "id": "Q_LOCATION",
            "field": FIELD_LOCATION,
            "priority": 23,
            "stage": "symptom_detail",
            "question": "Where exactly do you feel it?",
            "variants": [
                "Where exactly do you feel it?",
                "Which area is affected?",
                "Can you point to where the pain is?",
            ],
            "applies": lambda s: (
                bool(set(s["symptoms"]) & {"chest_pain", "abdominal_pain", "back_pain", "headache",
                                           "joint_pain", "muscle_pain", "ear_pain", "eye_pain"})
                and not _field_resolved(s, FIELD_LOCATION)
            ),
            "dataset_category": "initial_symptoms",
        },
        {
            "id": "Q_AGE",
            "field": FIELD_AGE,
            "priority": 20,
            "stage": "patient_context",
            "question": "What is your age?",
            "variants": [
                "What is your age?",
                "How old are you?",
                "Could you tell me your age?",
            ],
            "applies": lambda s: bool(s["symptoms"]) and s["age"] is None,
            "dataset_category": "patient_context",
        },
        {
            "id": "Q_CONDITIONS",
            "field": FIELD_CONDITIONS,
            "priority": 12,
            "stage": "patient_context",
            "question": "Do you have any existing medical conditions I should know about?",
            "variants": [
                "Do you have any existing medical conditions I should know about?",
                "Any long-term medical conditions?",
                "Is there any medical history I should factor in?",
            ],
            "applies": lambda s: (
                bool(s["symptoms"]) and not _field_resolved(s, FIELD_CONDITIONS)
            ),
            "dataset_category": "existing_conditions",
        },
        {
            "id": "Q_MEDICATIONS",
            "field": FIELD_MEDICATIONS,
            "priority": 11,
            "stage": "patient_context",
            "question": "Are you currently taking any medications?",
            "variants": [
                "Are you currently taking any medications?",
                "Do you take any medicines regularly?",
                "Anything you are taking at the moment?",
            ],
            "applies": lambda s: (
                bool(s["symptoms"]) and not _field_resolved(s, FIELD_MEDICATIONS)
            ),
            "dataset_category": "medications",
        },
        {
            "id": "Q_ALLERGIES",
            "field": FIELD_ALLERGIES,
            "priority": 10,
            "stage": "patient_context",
            "question": "Do you have any medication allergies?",
            "variants": [
                "Do you have any medication allergies?",
                "Are you allergic to any medicines?",
                "Any allergies I should be aware of?",
            ],
            "applies": lambda s: (
                bool(s["symptoms"]) and not _field_resolved(s, FIELD_ALLERGIES)
            ),
            "dataset_category": "allergies",
        },
        {
            "id": "Q_SEX",
            "field": FIELD_SEX,
            "priority": 15,
            "stage": "patient_context",
            "question": "Is the patient male or female?",
            "variants": [
                "Is the patient male or female?",
                "Are you male or female?",
            ],
            "applies": lambda s: (
                bool(s["symptoms"]) and s["sex"] is None
                and bool(_relevant_categories(s) & {"urological", "cardiovascular", "gastrointestinal"})
            ),
            "dataset_category": "patient_context",
        },
    ]


def _question_text(item: Dict[str, Any], state: Dict[str, Any]) -> str:
    """Pick a phrasing for this question that has not been used in the session."""
    variants = item.get("variants") or [item["question"]]
    asked = state.get("asked_questions", [])
    ask_counts = state.setdefault("field_ask_counts", {})
    count = ask_counts.get(item["field"], 0)

    for offset in range(len(variants)):
        candidate = variants[(count + offset) % len(variants)]
        if _normalize(candidate) not in asked:
            return candidate
    return variants[count % len(variants)]


def _select_question(state: Dict[str, Any], force_field: Optional[str] = None) -> Dict[str, Any]:
    """Deterministic next-question selection.

    A field that is already resolved (answered, skipped or marked unknown) is
    never asked again. An unresolved field can be asked again — but always with
    a different phrasing when one is available.
    """
    candidates = []
    for item in _question_catalog():
        if force_field and item["field"] != force_field:
            continue
        if not force_field:
            if _field_resolved(state, item["field"]):
                continue
            if item["field"] in state.get("unknown_fields", []) \
                    or item["field"] in state.get("skipped_fields", []):
                continue
        if not force_field and not item["applies"](state):
            continue
        candidates.append(item)

    if not candidates:
        return {
            "id": "Q_REVIEW",
            "field": "review",
            "question": "",
            "stage": state.get("stage", "review"),
        }

    # Prefer moving forward: do not immediately re-ask the field we just asked
    # unless it is the only thing left.
    last_field = state.get("last_question_field")
    others = [c for c in candidates if c["field"] != last_field]
    pool = others or candidates

    pool.sort(key=lambda c: (-c["priority"], c["id"]))
    chosen = pool[0]
    question = _question_text(chosen, state)

    return {**chosen, "question": question}


def _dataset_question_for(category: str, asked: set) -> Optional[str]:
    """Alternate phrasing from the dataset, used only if the catalog text was asked."""
    ds = load_dataset()
    for entry in ds["by_category"].get(category, []):
        q = entry.get("next_question")
        if q and _normalize(q) not in asked:
            return q
    return None


# ---------------------------------------------------------------------------
# State updates from a user message
# ---------------------------------------------------------------------------

def _split_list(raw: str) -> List[str]:
    parts = re.split(r",| and | & | with ", raw)
    return [p.strip(" .!?") for p in parts if p.strip(" .!?")]


def _extract_age(text: str) -> Optional[int]:
    m = AGE_RE.search(text)
    if not m:
        return None
    raw = next(g for g in m.groups() if g)
    try:
        age = int(raw)
    except ValueError:
        return None
    if 0 < age < 120:
        return age
    return None


def _extract_sex(text: str) -> Optional[str]:
    m = SEX_RE.search(text)
    if not m:
        return None
    value = m.group(2).lower()
    if value in ("male", "man", "boy"):
        return "male"
    if value in ("female", "woman", "girl"):
        return "female"
    return None


def _update_from_message(state: Dict[str, Any], text: str,
                         extraction: Dict[str, Any]) -> Dict[str, Any]:
    """Merge extracted information into state. Returns a summary of what changed."""
    changed: Dict[str, Any] = {}
    clinical = extraction.get("clinical_info", {})
    dataset_extract = _dataset_extract(text)

    # --- symptoms (positives) ---
    new_symptoms = []
    prior_symptoms = set(state["symptoms"])  # snapshot before this message's additions
    for sid in extraction.get("symptom_ids", []):
        if sid not in state["symptoms"]:
            # A symptom reported in a *later* message (alone or with other new
            # ones) is associated. Symptoms that arrive together in one message
            # (e.g. "fever and cough") are all primary — none is "associated".
            if prior_symptoms and sid not in state["negative_symptoms"]:
                state["associated_symptoms"].append(sid)
            state["symptoms"].append(sid)
            new_symptoms.append(sid)
            # Keep the patient's original wording alongside the normalized ID.
            originals = state.setdefault("symptom_originals", {})
            if sid not in originals:
                originals[sid] = text.strip()
        if sid in state["negative_symptoms"]:
            state["negative_symptoms"].remove(sid)
        if sid in state.get("unknown_fields", []):
            state["unknown_fields"].remove(sid)
    if new_symptoms:
        changed["symptoms"] = new_symptoms

    # --- fever follow-up: "yes" to "Do you have a fever as well?" adds fever ---
    if state.get("last_question_field") == FIELD_FEVER and "fever" not in state["symptoms"]:
        if re.match(r"^\s*(?:yes|yeah|yep|yup|i\s+(?:do|have|am))\b", text.strip().lower()):
            state["symptoms"].append("fever")
            new_symptoms.append("fever")
            changed["symptoms"] = new_symptoms
            originals = state.setdefault("symptom_originals", {})
            if "fever" not in originals:
                originals["fever"] = text.strip()

    # --- negated symptoms ---
    for sid in extraction.get("negative_symptom_ids", []):
        if sid not in state["negative_symptoms"]:
            state["negative_symptoms"].append(sid)
            changed.setdefault("negative_symptoms", []).append(sid)
        if sid in state["symptoms"]:
            state["symptoms"].remove(sid)
            state["notes"].append(
                f"Updated: {symptom_label(sid)} removed after you said you no longer have it."
            )

    # --- corrections such as "not my throat" that target a previously recorded symptom ---
    for phrase_match in re.finditer(
        r"(?:\bnot\b|\bno\s+longer\b|\bisn'?t\b|\bis\s+not\b)\s+(?:my\s+|the\s+)?([a-z][a-z ]{1,28})",
        text.lower(),
    ):
        phrase = phrase_match.group(1).strip(" .!?,")
        if not phrase:
            continue
        for sid in list(state["symptoms"]):
            cfg = SYMPTOM_CATALOG.get(sid)
            if not cfg:
                continue
            hit = phrase in cfg["label"].lower() or any(
                phrase in kw or kw in phrase for kw in cfg["keywords"]
            )
            if hit:
                state["symptoms"].remove(sid)
                if sid not in state["negative_symptoms"]:
                    state["negative_symptoms"].append(sid)
                changed.setdefault("negative_symptoms", []).append(sid)
                state["notes"].append(
                    f"Updated: {symptom_label(sid)} removed because you corrected it."
                )

    # --- dataset-driven extraction (exact example matches) ---
    if dataset_extract.get("symptoms"):
        for sid in dataset_extract["symptoms"]:
            if sid in SYMPTOM_CATALOG and sid not in state["symptoms"]:
                state["symptoms"].append(sid)
                changed.setdefault("symptoms", []).append(sid)
    if dataset_extract.get("negative_symptoms"):
        for sid in dataset_extract["negative_symptoms"]:
            if sid in SYMPTOM_CATALOG and sid not in state["negative_symptoms"]:
                state["negative_symptoms"].append(sid)
                if sid in state["symptoms"]:
                    state["symptoms"].remove(sid)

    # --- duration ---
    duration_days = None
    onset = clinical.get("onset", {})
    if onset.get("duration_text"):
        duration_days = extract_duration_days(onset["duration_text"])
    if duration_days is None:
        duration_days = extract_duration_days(text)
    if duration_days is None and dataset_extract.get("duration_days"):
        duration_days = int(dataset_extract["duration_days"])
    if duration_days is not None:
        state["duration_days"] = duration_days
        state["duration_text"] = dataset_extract.get("duration_text") or onset.get("duration_text") \
            or f"{duration_days} day{'s' if duration_days != 1 else ''}"
        changed["duration_days"] = duration_days

    # --- severity / progression ---
    if clinical.get("severity") not in (None, "not_specified"):
        state["severity"] = clinical["severity"]
        changed["severity"] = clinical["severity"]
    elif dataset_extract.get("severity"):
        state["severity"] = dataset_extract["severity"]
        changed["severity"] = dataset_extract["severity"]

    if clinical.get("progression") not in (None, "not_specified"):
        state["progression"] = clinical["progression"]
        changed["progression"] = clinical["progression"]
    elif dataset_extract.get("progression"):
        state["progression"] = dataset_extract["progression"]
        changed["progression"] = dataset_extract["progression"]

    # --- body location / triggers ---
    for loc in clinical.get("body_locations", []):
        if loc not in state["body_locations"]:
            state["body_locations"].append(loc)
    for trig in clinical.get("triggers", []):
        if trig not in state["triggers"]:
            state["triggers"].append(trig)

    # --- demographics ---
    age = _extract_age(text)
    if age is not None:
        state["age"] = age
        changed["age"] = age
    elif dataset_extract.get("age") is not None and state["age"] is None:
        state["age"] = dataset_extract["age"]
        changed["age"] = state["age"]

    sex = _extract_sex(text)
    if sex is not None:
        state["sex"] = sex
        changed["sex"] = sex
    elif dataset_extract.get("sex") and state["sex"] is None:
        state["sex"] = dataset_extract["sex"]
        changed["sex"] = state["sex"]

    # Patient name ("my name is Sarah", "I'm John", "this is Mary").
    if state.get("patient_name") is None:
        name_match = re.search(
            r"(?i)\b(?:my\s+name\s+is|i'?m|i\s+am|this\s+is|call\s+me)\s+"
            r"([A-Z][a-zA-Z]{1,20})\b", text,
        )
        if name_match:
            candidate = name_match.group(1)
            # Skip common non-name words that can follow these phrases.
            if candidate.lower() not in (
                "not", "fine", "okay", "ok", "sure", "here", "so", "very",
                "really", "just", "also", "still", "feeling", "having",
            ):
                state["patient_name"] = candidate
                changed["patient_name"] = candidate

    # --- conditions / medications / allergies ---
    added_conditions, removed_conditions = _capture_conditions(text)
    if added_conditions:
        existing = [c.lower() for c in state["existing_conditions"]]
        for item in added_conditions:
            if item.lower() not in existing:
                state["existing_conditions"].append(item)
                changed.setdefault("existing_conditions", []).append(item)
    if removed_conditions:
        for item in removed_conditions:
            if item in state["existing_conditions"]:
                state["existing_conditions"].remove(item)
                changed.setdefault("existing_conditions_removed", []).append(item)
    if not added_conditions and not removed_conditions and \
            re.search(r"(?i)^\s*(?:i\s+)?(?:have\s+)?(?:no|none|nothing)\b[^.]*$|"
                      r"\bno\s+(?:medical\s+)?conditions\b", text) and \
            state.get("last_question_field") == FIELD_CONDITIONS:
        state["existing_conditions"] = []
        state["answers"][FIELD_CONDITIONS] = text.strip()
        changed["existing_conditions"] = []

    med_items = _capture_terms(text, MEDICATION_PHRASE_RE)
    if not med_items:
        # Bare drug names ("I've been taking ibuprofen", "My doctor put me on metformin").
        med_items = _bare_drug_scan(text)
    if med_items:
        existing = [c.lower() for c in state["medications"]]
        for item in med_items:
            if item.lower() not in existing:
                state["medications"].append(item)
                changed.setdefault("medications", []).append(item)
    elif state.get("last_question_field") == FIELD_MEDICATIONS and \
            re.search(r"(?i)^\s*(?:i\s+)?(?:take|on|using)?\s*(?:no|none|nothing)\b", text):
        state["medications"] = []
        state["answers"][FIELD_MEDICATIONS] = text.strip()
        changed["medications"] = []

    allergy_items = _capture_terms(text, ALLERGY_PHRASE_RE)
    if not allergy_items:
        noun_matches = [m.group(1).strip() for m in ALLERGY_NOUN_RE.finditer(text)]
        stop = {"food", "drug", "medicine", "medication", "seasonal", "pet",
                "environmental", "animal", "general", "known", "no", "any",
                "some", "other", "such"}
        allergy_items = [n for n in noun_matches if n.lower() not in stop]
    if re.search(r"(?i)\ballerg|\bhives\b|\bbreak(?:ing)?\s+out\b", text) or allergy_items:
        allergy_items = _normalize_allergens(allergy_items + _bare_allergen_scan(text))
    if allergy_items:
        existing = [c.lower() for c in state["allergies"]]
        for item in allergy_items:
            if item.lower() not in existing:
                state["allergies"].append(item)
                changed.setdefault("allergies", []).append(item)
    elif state.get("last_question_field") == FIELD_ALLERGIES and \
            re.search(r"(?i)^\s*(?:i\s+)?(?:have\s+)?(?:no|none|nothing)\b", text):
        state["allergies"] = []
        state["answers"][FIELD_ALLERGIES] = text.strip()
        changed["allergies"] = []

    # --- complaint categories (kept fresh for safety screening / relevance) ---
    # Only refresh categories when this message actually contributed clinical
    # content (new symptoms, conditions, etc.). Plain answers like "2 days"
    # must not wipe the categories recorded from the symptom description.
    if new_symptoms or added_conditions or med_items or allergy_items \
            or duration_days is not None or changed.get("severity") is not None \
            or changed.get("progression") is not None:
        new_cats = extraction.get("complaint_categories") or []
        # Merge with existing so a follow-up answer never drops earlier context.
        merged = list(state.get("complaint_categories") or [])
        for cat in new_cats:
            if cat and cat not in merged and cat != "general":
                merged.append(cat)
        if merged:
            state["complaint_categories"] = merged
        elif new_cats:
            state["complaint_categories"] = new_cats
    state["user_intent"] = extraction.get("user_intent", state.get("user_intent", "symptom_description"))

    return changed


def _attribute_qualitative_answer(state: Dict[str, Any], text: str,
                                  changed: Dict[str, Any]) -> Optional[str]:
    """Record answers that carry no structured extraction against the asked field.

    This is what stops the bot re-asking a question the user already answered in
    free text (e.g. "It happens at rest" for an exertion question).
    """
    if changed:
        return None

    field = state.get("last_question_field")
    if not field or field in ("review", "meta"):
        return None

    stripped = text.strip()

    if SKIP_RE.match(stripped):
        if field not in state["unknown_fields"]:
            state["unknown_fields"].append(field)
        if field not in state["skipped_fields"]:
            state["skipped_fields"].append(field)
        state["answers"][field] = stripped
        return "skipped"

    if AMBIGUOUS_RE.match(stripped):
        if field in (FIELD_SEVERITY, FIELD_PROGRESSION, FIELD_SAFETY, FIELD_SYMPTOMS):
            return "ambiguous"
        state["unknown_fields"].append(field) if field not in state["unknown_fields"] else None
        state["answers"][field] = stripped
        return "ambiguous_recorded"

    # Free-text answer that still resolves the field (e.g. "it is at rest").
    state["answers"][field] = stripped
    if field in state.get("unknown_fields", []):
        state["unknown_fields"].remove(field)
    return "recorded"


# ---------------------------------------------------------------------------
# Emergency screening + reply composition
# ---------------------------------------------------------------------------

def _emergency_message(indicator: Dict[str, str]) -> str:
    return (
        f"This may be a medical emergency: {indicator['description']}. "
        "Please contact your local emergency number (for example 911 or 112) or go to the "
        "nearest emergency department now. If you can, ask someone to stay with you. "
        "This system cannot call for you."
    )


def _stage_progress(state: Dict[str, Any]) -> Dict[str, str]:
    symptom_done = bool(state["symptoms"])
    context_done = (
        state["duration_days"] is not None
        and (state["severity"] is not None or FIELD_SEVERITY in state["unknown_fields"]
             or FIELD_SEVERITY in state["skipped_fields"])
        and (state["progression"] is not None or FIELD_PROGRESSION in state["unknown_fields"]
             or FIELD_PROGRESSION in state["skipped_fields"])
    )
    if state.get("assessment_id"):
        return {stage: "completed" for stage in PIPELINE_STAGES}
    return {
        "symptom_extraction": "completed" if symptom_done else "in_progress",
        "context_extraction": "completed" if context_done else ("in_progress" if symptom_done else "pending"),
        "risk_screening": "completed" if symptom_done and _safety_done(state) else ("in_progress" if symptom_done else "pending"),
        "prediction": "pending",
        "evidence_retrieval": "pending",
        "recommendation": "pending",
        "safety_validation": "pending",
    }


def _missing_information(state: Dict[str, Any]) -> List[str]:
    missing = []
    if not state["symptoms"]:
        missing.append("which symptoms you are experiencing")
    if not _field_resolved(state, FIELD_DURATION):
        missing.append("when your symptoms started")
    if not _field_resolved(state, FIELD_PROGRESSION):
        missing.append("whether symptoms are improving or worsening")
    if not _field_resolved(state, FIELD_SEVERITY):
        missing.append("how severe your symptoms are")
    if state["symptoms"] and not _safety_done(state):
        missing.append("a safety check on warning signs")
    return missing


def _has_pending_questions(state: Dict[str, Any]) -> bool:
    """True while at least one applicable question is still unanswered."""
    for item in _question_catalog():
        if item["field"] in state.get("unknown_fields", []) \
                or item["field"] in state.get("skipped_fields", []):
            continue
        if _field_resolved(state, item["field"]):
            continue
        if item["applies"](state):
            return True
    return False


def _is_ready(state: Dict[str, Any]) -> bool:
    return not _missing_information(state)


def _summary_text(state: Dict[str, Any]) -> str:
    lines = ["Here is what I have so far:"]
    if state["symptoms"]:
        labels = [symptom_label(s) for s in state["symptoms"]]
        lines.append("• Symptoms: " + ", ".join(labels))
    if state["negative_symptoms"]:
        lines.append("• Not present: " + ", ".join(symptom_label(s) for s in state["negative_symptoms"]))
    if state["duration_text"] or state["duration_days"] is not None:
        lines.append(f"• Duration: {state.get('duration_text') or str(state['duration_days']) + ' days'}")
    if state["severity"]:
        lines.append(f"• Severity: {state['severity']}")
    if state["progression"]:
        lines.append(f"• Trend: {state['progression']}")
    if state["age"] or state["sex"] or state["existing_conditions"]:
        ctx = []
        if state["age"]:
            ctx.append(f"age {state['age']}")
        if state["sex"]:
            ctx.append(state["sex"])
        if state["existing_conditions"]:
            ctx.append("conditions: " + ", ".join(state["existing_conditions"]))
        lines.append("• Patient: " + "; ".join(ctx))
    if state["emergency"]:
        lines.append("• Warning signs: " + "; ".join(e["description"] for e in state["emergency"]))
    else:
        lines.append("• Warning signs: none reported")

    missing = _missing_information(state)
    if missing:
        lines.append("")
        lines.append("Still needed: " + "; ".join(missing) + ".")

    lines.append("")
    lines.append("Does this look right? You can edit anything in the panel on the right, "
                 "then choose Run Assessment to continue.")
    return "\n".join(lines)


def _suggestions_for(field: Optional[str]) -> List[str]:
    suggestions = {
        FIELD_SYMPTOMS: ["Fever and cough", "Headache", "Stomach pain"],
        FIELD_DURATION: ["1 day", "3 days", "About a week"],
        FIELD_SEVERITY: ["Mild", "Moderate", "Severe"],
        FIELD_PROGRESSION: ["Getting better", "About the same", "Getting worse"],
        FIELD_SAFETY: ["No", "Yes — I have chest pain", "Yes — I cannot breathe"],
        FIELD_FEVER: ["Yes", "No"],
        FIELD_AGE: ["Under 18", "34", "Prefer not to say"],
        FIELD_SEX: ["Male", "Female"],
        FIELD_CONDITIONS: ["No known conditions", "Diabetes", "Asthma"],
        FIELD_MEDICATIONS: ["No medications", "I take metformin"],
        FIELD_ALLERGIES: ["No allergies", "Penicillin"],
        FIELD_ASSOCIATED: ["No other symptoms", "Also feverish", "Also dizzy"],
        FIELD_LOCATION: ["Left side", "Lower back", "Across the chest"],
    }
    return suggestions.get(field or "", [])


def _compose_reply(state: Dict[str, Any], new_emergencies: List[Dict[str, str]],
                   disposition: Optional[str], text: str) -> Dict[str, Any]:
    """Build the assistant reply. Emergency guidance always comes first."""
    parts: List[str] = []
    urgent = False

    if new_emergencies:
        urgent = True
        for indicator in new_emergencies[:1]:
            parts.append(_emergency_message(indicator))
        # Do not delay emergency advice by asking more routine questions.
        # Preserve the emergency stage (registration would overwrite it).
        state["stage"] = "emergency"
        return {
            "reply": "\n\n".join(parts),
            "urgent": urgent,
            "suggestions": ["I am safe now", "I have called for help"],
        }

    for note in state.get("notes", []):
        parts.append(note)

    if disposition == "restart":
        return {
            "reply": "\n\n".join(parts + ["I have cleared the previous answers. " ]) if parts
                     else "I have cleared the previous answers.",
            "urgent": urgent,
            "suggestions": [],
        }

    if disposition == "clarification" or disposition == "ambiguous":
        question = state.get("clarification") or "Could you clarify what you mean?"
        parts.append(question)
        field = state.get("last_question_field")
        suggestions = _suggestions_for(field) or ["Mild", "Moderate", "Severe"]
        return {
            "reply": "\n\n".join(parts),
            "urgent": urgent,
            "suggestions": suggestions,
        }

    if disposition == "contradiction":
        parts.append(state.get("clarification", "Could you confirm that?"))
        return {"reply": "\n\n".join(parts), "urgent": urgent, "suggestions": ["Yes", "No"]}

    if disposition == "meta":
        return {"reply": "\n\n".join(parts) if parts else state.get("notes", [""])[-1],
                "urgent": urgent, "suggestions": []}

    if disposition == "review":
        parts.append(_summary_text(state))
        return {"reply": "\n\n".join(parts), "urgent": urgent,
                "suggestions": ["Looks right", "Fix something"]}

    question_item = _select_question(state)
    question = question_item.get("question") or ""

    if question:
        question = _register_question(state, question_item)
        parts.append(question)
    else:
        missing = _missing_information(state)
        if missing:
            parts.append("I still need a bit more before I can run the assessment: "
                         + "; ".join(missing) + ".")
        else:
            state["stage"] = "review"
            parts.append(_summary_text(state))

    return {
        "reply": "\n\n".join(parts),
        "urgent": urgent,
        "suggestions": _suggestions_for(state.get("last_question_field")),
    }


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------

def handle_message(session_id: str, text: str) -> Dict[str, Any]:
    state = get_session(session_id)
    if state is None:
        state = start_session(session_id)

    text = (text or "").strip()
    if not text:
        return _payload(state, "Could you tell me a bit more?")

    state["conversation_history"].append({
        "role": "user", "content": text, "timestamp": _now(),
    })
    state["clarification"] = None
    state["notes"] = []

    disposition: Optional[str] = None

    # 1. restart / completion intents
    if RESTART_RE.search(text):
        fresh = _new_state(session_id)
        fresh["conversation_history"] = state["conversation_history"]
        fresh["assessment_id"] = state.get("assessment_id")
        state = fresh
        opening = _select_question(state, force_field=FIELD_SYMPTOMS)
        question = _register_question(state, opening)
        state["conversation_history"].append({
            "role": "assistant", "content": question, "timestamp": _now(),
        })
        _save(state)
        return _payload(state, "I have cleared the previous answers. " + question)

    # 1b. pure social greeting — greet back, do not record it as a symptom or answer
    if GREET_RE.match(text):
        if state["symptoms"]:
            # Mid-conversation greeting: acknowledge without touching answers.
            greeting = "Hello again! We already have your symptoms on record. "
        else:
            greeting = (
                "Hello! I am here to help you describe your symptoms. "
            )
        question_item = _select_question(state)
        question = question_item.get("question") or "What symptoms are you experiencing?"
        # Register the follow-up question normally, but never write the greeting
        # text into answers or treat it as clinical content.
        question = _register_question(state, question_item) if question_item.get("id") else question
        reply = greeting + question
        state["conversation_history"].append({
            "role": "assistant", "content": reply, "timestamp": _now(),
        })
        _save(state)
        return _payload(state, reply, suggestions=[
            "Fever and cough", "Headache for 2 days", "Stomach pain",
        ])

    # 2. extraction
    extraction = extract_clinical_info(text)
    changed = _update_from_message(state, text, extraction)

    # 3. emergency screening (runs before anything else is answered)
    new_emergencies = [
        e for e in extraction.get("emergency_indicators", [])
        if e["type"] not in {x["type"] for x in state["emergency"]}
    ]
    for indicator in new_emergencies:
        state["emergency"].append(indicator)
    if new_emergencies:
        state["emergency_escalated"] = True
        state["risk_screening"] = {
            "status": "escalated",
            "emergency_flags": list(state["emergency"]),
        }
        state["stage"] = "emergency"
    elif state["symptoms"] and state["risk_screening"]["status"] == "in_progress":
        state["risk_screening"] = {
            "status": "screened",
            "emergency_flags": [],
        }

    # 4. contradiction: user negated a symptom already recorded
    contradiction = None
    for sid in extraction.get("negative_symptom_ids", []):
        if sid in (state.get("notes_symptoms_confirmed") or []):
            continue
        if f"Updated: {symptom_label(sid)} removed" in " ".join(state["notes"]):
            contradiction = sid
            break

    # 5. qualify the answer type
    done_intent = bool(DONE_RE.match(text))

    # A direct "no" / "nope" (or a negation of the red-flag symptoms) answers the
    # safety question with a denial. A "yes" (or an affirmative mention of the
    # red-flag symptoms) escalates immediately.
    if state.get("last_question_field") == FIELD_SAFETY \
            and FIELD_SAFETY not in state["answers"]:
        lowered = text.strip().lower()
        negated_red_flag = any(
            s in state["negative_symptoms"]
            for s in ("chest_pain", "breathing_difficulty", "confusion", "neck_stiffness")
        )
        # Denial: "no", "nope", "none", "not really", "I don't think so", "negative"
        if re.match(r"^\s*(?:no|nope|none|not really|i\s+don'?t\s+think\s+so|negative)\b",
                    lowered) \
                or (negated_red_flag and re.search(r"(?i)\bno\b|don'?t|without|not\b", lowered)):
            state["answers"][FIELD_SAFETY] = text.strip()
            changed["safety_screening"] = True
            done_intent = False  # a safety denial is an answer, not an interview close
        # Affirmative: bare "yes/yeah/yep" or naming a red-flag symptom.
        # (Avoid matching "I have a cough" — that is a symptom report, not a
        # safety affirmation.)
        elif re.match(r"^\s*(?:yes|yeah|yep|yup|affirmative|yes[,;.\s])", lowered) \
                or re.search(r"(?i)\b(severe\s+)?(chest\s+pain|breath(?:less|ing)|"
                             r"can'?t\s+breathe|difficulty\s+breathing|confus(?:ed|ion)|"
                             r"short(?:ness)?\s+of\s+breath)\b", lowered):
            state["answers"][FIELD_SAFETY] = text.strip()
            changed["safety_screening"] = True
            done_intent = False
            # Treat a positive safety screen as an emergency warning sign.
            warning = {
                "type": "safety_screen_positive",
                "description": ("the user reported chest pain, difficulty breathing at rest, "
                                "or new confusion during the safety screening"),
            }
            if warning["type"] not in {e["type"] for e in state["emergency"]}:
                state["emergency"].append(warning)
                state["emergency_escalated"] = True
                state["risk_screening"] = {
                    "status": "escalated",
                    "emergency_flags": list(state["emergency"]),
                }
                state["stage"] = "emergency"
                new_emergencies = [warning]

    if not new_emergencies and not done_intent:
        disposition = _attribute_qualitative_answer(state, text, changed)

    if disposition == "ambiguous":
        field = state.get("last_question_field")
        counts = state.setdefault("clarification_counts", {})
        counts[field] = counts.get(field, 0) + 1
        if counts[field] >= 2:
            # The user cannot give a clearer answer — record it as unknown and move on
            # rather than asking the same thing a third time.
            if field and field not in state["unknown_fields"]:
                state["unknown_fields"].append(field)
            state["notes"].append(
                "I could not get a clearer answer for that, so I have recorded it as unknown."
            )
            disposition = None
        elif field == FIELD_SEVERITY:
            state["clarification"] = "Just to confirm — would you describe it as mild, moderate, or severe?"
        elif field == FIELD_PROGRESSION:
            state["clarification"] = "Just to confirm — is it getting better, staying the same, or getting worse?"
        elif field == FIELD_SAFETY:
            state["clarification"] = "I need a clear answer for this one: are you having those warning signs right now — yes or no?"
        else:
            state["clarification"] = "Could you be a little more specific?"
    elif disposition == "skipped":
        field = state.get("last_question_field")
        state["notes"].append("Noted — I will not ask that again.")

    # 6. meta intents (evidence / recommendation / explanation requests)
    if disposition not in ("ambiguous",) and not new_emergencies:
        if EVIDENCE_QUESTION_RE.search(text) and not changed:
            disposition = "meta"
            if state.get("assessment_id"):
                state["notes"].append(
                    "Evidence for this assessment is shown on the Evidence tab. Each source lists "
                    "its retrieval score and matched search terms so you can judge how well it fits."
                )
            else:
                state["notes"].append(
                    "Evidence is retrieved after the assessment runs. Finish the interview and "
                    "choose Run Assessment — the Evidence tab will then show the sources found "
                    "for your symptoms, with their retrieval scores."
                )
        elif done_intent:
            # Closing the interview: record whatever was still pending as skipped so
            # it is never re-asked, and mark the record ready for review.
            pending = state.get("last_question_field")
            if pending and pending not in ("review", "meta") \
                    and pending not in state["answers"] \
                    and pending not in state["skipped_fields"] \
                    and pending not in state["unknown_fields"]:
                state["skipped_fields"].append(pending)
                state["notes"].append("Noted — I will not ask that again.")
            state["stage"] = "review"
            state["completion_status"] = "ready_for_review"
            disposition = "review"

    # 7. move answered fields out of "missing"
    if changed:
        for field in list(changed.keys()):
            if field in state.get("unknown_fields", []):
                state["unknown_fields"].remove(field)

    state["missing_information"] = _missing_information(state)

    # 8. decide readiness / stage
    if disposition == "review":
        state["completion_status"] = "ready_for_review" if _is_ready(state) else "incomplete"
    elif state["symptoms"] and _is_ready(state) and not _has_pending_questions(state) \
            and state["stage"] not in ("review", "emergency"):
        state["stage"] = "review"
        state["completion_status"] = "ready_for_review"
    elif state["stage"] == "review" and not _is_ready(state):
        state["stage"] = "symptom_detail"
        state["completion_status"] = "in_progress"

    # 9. compose reply
    if contradiction and disposition not in ("ambiguous",):
        disposition = "contradiction"
        state["clarification"] = (
            f"Earlier you had mentioned {symptom_label(contradiction)}. "
            f"I have removed it — please confirm that is correct."
        )

    result = _compose_reply(state, new_emergencies, disposition, text)
    reply = result["reply"]
    state["conversation_history"].append({
        "role": "assistant", "content": reply, "timestamp": _now(),
    })
    state["stage_progress"] = _stage_progress(state)
    state["suggestions"] = result.get("suggestions", [])
    _save(state)

    return _payload(state, reply, urgent=result.get("urgent", False),
                    suggestions=result.get("suggestions", []))


def _payload(state: Dict[str, Any], reply: str, urgent: bool = False,
             suggestions: Optional[List[str]] = None) -> Dict[str, Any]:
    return {
        "session_id": state["session_id"],
        "assessment_id": state.get("assessment_id"),
        "reply": reply,
        "urgent": urgent,
        "stage": state.get("stage"),
        "completion_status": state.get("completion_status"),
        "ready": _is_ready(state),
        "emergency": state.get("emergency", []),
        "suggestions": suggestions if suggestions is not None else state.get("suggestions", []),
        "missing_information": state.get("missing_information", []),
        "stage_progress": _stage_progress(state),
        "state": public_state(state),
        "history": state.get("conversation_history", []),
    }


def public_state(state: Dict[str, Any]) -> Dict[str, Any]:
    """Shape the state for the frontend side panel."""
    return {
        "session_id": state["session_id"],
        "assessment_id": state.get("assessment_id"),
        "stage": state.get("stage"),
        "completion_status": state.get("completion_status"),
        "symptoms": [
            {"id": s, "label": symptom_label(s)} for s in state.get("symptoms", [])
        ],
        "negative_symptoms": [
            {"id": s, "label": symptom_label(s)} for s in state.get("negative_symptoms", [])
        ],
        "associated_symptoms": [
            {"id": s, "label": symptom_label(s)} for s in state.get("associated_symptoms", [])
        ],
        "duration_days": state.get("duration_days"),
        "duration_text": state.get("duration_text"),
        "severity": state.get("severity"),
        "progression": state.get("progression"),
        "body_locations": state.get("body_locations", []),
        "triggers": state.get("triggers", []),
        "age": state.get("age"),
        "sex": state.get("sex"),
        "patient_name": state.get("patient_name"),
        "symptom_originals": state.get("symptom_originals", {}),
        "existing_conditions": state.get("existing_conditions", []),
        "medications": state.get("medications", []),
        "allergies": state.get("allergies", []),
        "emergency": state.get("emergency", []),
        "risk_screening": state.get("risk_screening", {}),
        "missing_information": state.get("missing_information", []),
        "unknown_fields": state.get("unknown_fields", []),
        "complaint_categories": state.get("complaint_categories", []),
        "stage_progress": _stage_progress(state),
        "ready": _is_ready(state),
        "notes": state.get("notes", []),
    }


def mark_assessment_complete(session_id: str, assessment_id: str) -> None:
    state = get_session(session_id)
    if not state:
        return
    state["assessment_id"] = assessment_id
    state["completion_status"] = "completed"
    state["stage"] = "complete"
    state["stage_progress"] = {stage: "completed" for stage in PIPELINE_STAGES}
    _save(state)


def assessment_payload_from_state(state: Dict[str, Any]) -> Dict[str, Any]:
    """Build the structured fields the assessment pipeline needs from conversation state."""
    patient_messages = [
        m["content"] for m in state.get("conversation_history", []) if m.get("role") == "user"
    ]
    return {
        "text": " ".join(patient_messages),
        "symptoms": list(state.get("symptoms", [])),
        "symptom_originals": dict(state.get("symptom_originals", {})),
        "negative_symptoms": list(state.get("negative_symptoms", [])),
        "complaint_categories": list(state.get("complaint_categories", [])),
        "age": state.get("age"),
        "sex": state.get("sex"),
        "patient_name": state.get("patient_name"),
        "duration_days": state.get("duration_days"),
        "severity": state.get("severity"),
        "progression": state.get("progression"),
        "existing_conditions": state.get("existing_conditions", []),
        "medications": state.get("medications", []),
        "allergies": state.get("allergies", []),
        "emergency_indicators": list(state.get("emergency", [])),
        "body_locations": list(state.get("body_locations", [])),
        "triggers": list(state.get("triggers", [])),
    }
