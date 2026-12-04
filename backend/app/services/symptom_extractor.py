from typing import Dict, Any, List, Optional, Tuple
import re

from app.services import image_manifest


COMPLAINT_CATEGORIES = {
    "respiratory": {
        "keywords": ["breath", "breathing", "cough", "wheeze", "wheezing", "chest tight", "chest pressure",
                      "short of breath", "can't breathe", "can't catch breath", "air hunger", "gasping",
                      "runny nose", "stuffy nose", "blocked nose", "sneezing", "sore throat", "hoarse",
                      "congestion", "post nasal", "sinus"],
        "follow_ups": [
            "Does the breathing difficulty happen at rest or only with activity?",
            "Is the cough producing any mucus or is it dry?",
            "Do you have any wheezing or chest tightness?",
            "Have you had any fever or recent cold/flu?",
            "Do you smoke or have you been around smoke/dust?",
            "Any swelling of the ankles or lying-flat breathlessness?",
        ],
    },
    "cardiovascular": {
        "keywords": ["heart", "chest pain", "palpitation", "racing heart", "heart pounding",
                      "heart skipping", "irregular heartbeat", "high blood pressure", "blood pressure",
                      "swollen legs", "swollen ankles", "fainting", "passed out", "lightheaded"],
        "follow_ups": [
            "Where exactly is the chest pain or discomfort?",
            "Does it happen at rest or with exertion?",
            "How long does it last?",
            "Any associated shortness of breath, sweating, or nausea?",
            "Do you have a history of heart disease or high blood pressure?",
            "Any recent physical or emotional stress?",
        ],
    },
    "neurological": {
        "keywords": ["headache", "head pain", "migraine", "dizzy", "dizziness", "vertigo", "spinning",
                      "everything is spinning", "room spinning", "numbness", "tingling", "weakness",
                      "paralysis", "seizure", "convulsion", "confusion", "memory", "vision",
                      "blurred vision", "double vision", "difficulty speaking", "slurred speech",
                      "balance", "tremor", "shaking"],
        "follow_ups": [
            "Where exactly is the pain or numbness?",
            "Is it on one side or both sides?",
            "When did it start and how has it changed?",
            "Are there any triggers or things that make it worse?",
            "Any nausea, vomiting, or sensitivity to light?",
            "Any recent head injury or fall?",
            "Have you had this before?",
        ],
    },
    "gastrointestinal": {
        "keywords": ["stomach", "abdomen", "belly", "nausea", "vomiting", "diarrhea", "constipation",
                      "heartburn", "acid reflux", "bloating", "gas", "appetite", "eating", "swallow",
                      "bowel", "blood in stool", "black stool", "indigestion", "stomach ache",
                      "stomach pain", "cramp", "cramping", "food poisoning", "ulcer"],
        "follow_ups": [
            "Where exactly in the abdomen is the pain?",
            "Is it constant or does it come and goes?",
            "When did it start and what were you doing/eating?",
            "Any vomiting, diarrhea, or constipation?",
            "Any relation to meals — better or worse after eating?",
            "Any blood in vomit or stool?",
            "Any fever or weight loss?",
        ],
    },
    "musculoskeletal": {
        "keywords": ["pain", "ache", "aching", "sore", "stiff", "swollen", "swelling", "joint",
                      "bone", "muscle", "back", "neck", "knee", "shoulder", "hip", "ankle",
                      "wrist", "elbow", "sprain", "strain", "fracture", "fell", "fall", "injury",
                      "hurt", " injured", "twisted", "strained"],
        "follow_ups": [
            "Where exactly is the pain?",
            "What happened — was there an injury or did it start gradually?",
            "Can you move the area normally?",
            "Is there swelling, bruising, or deformity?",
            "What makes it better or worse?",
            "How severe is the pain on a scale of 1-10?",
        ],
    },
    "urological": {
        "keywords": ["urin", "pee", "peeing", "urination", "burning urination", "blood in urine",
                      "frequent urination", "nocturia", "incontinence", "kidney", "flank pain",
                      "bladder", "renal"],
        "follow_ups": [
            "Is there pain, burning, or urgency when urinating?",
            "Is there any blood in the urine?",
            "How often are you urinating — more than usual?",
            "Any fever, back/flank pain, or nausea?",
            "Any recent change in fluid intake?",
            "Any new medications or supplements?",
        ],
    },
    "dermatological": {
        "keywords": ["rash", "skin", "itch", "itching", "hives", "bump", "blister", "lesion",
                      "acne", "eczema", "dry skin", "redness", "swelling of skin", "wound",
                      "cut", "bruise", "burn", "sore", "discoloration"],
        "follow_ups": [
            "Where on the body is the rash or skin change?",
            "When did it start and has it spread?",
            "Is it itchy, painful, or both?",
            "Any new soaps, detergents, medications, or foods?",
            "Any fever or feeling unwell?",
            "Has it been there before or is this new?",
        ],
    },
    "ophthalmological": {
        "keywords": ["eye", "vision", "seeing", "blurry", "blurred", "double vision", "spot",
                      "floaters", "flash", "red eye", "eye pain", "eye watering", "tearing",
                      "light sensitivity", "foreign body", "something in eye"],
        "follow_ups": [
            "Which eye is affected — one or both?",
            "When did the problem start?",
            "Any pain, redness, or discharge?",
            "Any injury or exposure to chemicals/foreign bodies?",
            "Any changes in vision — blurriness, spots, or floaters?",
            "Any headache or nausea with the eye symptoms?",
        ],
    },
    "ent": {
        "keywords": ["ear", "hearing", "tinnitus", "ringing in ear", "earache", "ear pain",
                      "nosebleed", "throat", "swallowing", "voice", "hoarseness", "tongue",
                      "mouth", "tooth", "teeth", "gum", "dental"],
        "follow_ups": [
            "Which side is affected?",
            "When did it start?",
            "Any pain, discharge, or hearing change?",
            "Any fever or swelling?",
            "Any recent cold, flu, or upper respiratory infection?",
            "Any injury to the area?",
        ],
    },
    "psychological": {
        "keywords": ["anxious", "anxiety", "depressed", "depression", "panic", "mood",
                      "sleep", "insomnia", "nightmare", "stress", "overwhelmed", "sad",
                      "irritable", "concentrat", "focus", "appetite change", "suicid"],
        "follow_ups": [
            "How long have you been feeling this way?",
            "Is it affecting your daily activities or work?",
            "Any specific events or stressors?",
            "Any changes in sleep or appetite?",
            "Any thoughts of self-harm or suicide?",
            "Have you talked to anyone about how you feel?",
        ],
    },
    "systemic": {
        "keywords": ["fever", "temperature", "chills", "sweating", "night sweats", "fatigue",
                      "tired", "weak", "weakness", "weight loss", "weight gain", "malaise",
                      "feeling unwell", "generally unwell", "lymph node", "swollen gland"],
        "follow_ups": [
            "When did these symptoms start?",
            "How high has the fever been?",
            "Any other symptoms — cough, pain, rash, or changes in urination?",
            "Any recent travel, sick contacts, or new medications?",
            "Any night sweats or unexplained weight change?",
            "How are your energy levels compared to normal?",
        ],
    },
}


SYMPTOM_CATALOG: Dict[str, Dict[str, Any]] = {
    "fever": {
        "label": "Fever",
        "category": "systemic",
        "keywords": ["fever", "high temperature", "temperature is high", "feverish",
                     "burning up", "temperature of"],
    },
    "chills": {
        "label": "Chills",
        "category": "systemic",
        "keywords": ["chills", "shivering", "shivers", "the chills", "shaking with cold"],
    },
    "cough": {
        "label": "Cough",
        "category": "respiratory",
        "keywords": ["cough", "coughing", "hacking cough", "dry cough", "chesty cough", "phlegm"],
    },
    "breathing_difficulty": {
        "label": "Difficulty breathing",
        "category": "respiratory",
        "keywords": ["shortness of breath", "short of breath", "difficulty breathing",
                     "hard to breathe", "can't breathe", "cannot breathe", "breathless",
                     "struggling to breathe", "air hunger", "out of breath", "dyspnea",
                     "can't catch my breath", "gasping for air"],
    },
    "wheezing": {
        "label": "Wheezing",
        "category": "respiratory",
        "keywords": ["wheezing", "wheeze", "whistling when breathing", "whistling breath"],
    },
    "chest_pain": {
        "label": "Chest pain",
        "category": "cardiovascular",
        "keywords": ["chest pain", "chest tightness", "chest pressure", "tight chest",
                     "pain in my chest", "squeezing chest", "crushing chest"],
    },
    "sore_throat": {
        "label": "Sore throat",
        "category": "ent",
        "keywords": ["sore throat", "throat pain", "painful throat", "scratchy throat", "throat feels raw"],
    },
    "runny_nose": {
        "label": "Runny or blocked nose",
        "category": "respiratory",
        "keywords": ["runny nose", "stuffy nose", "blocked nose", "nasal congestion", "congestion",
                     "post nasal", "sinus congestion"],
    },
    "sneezing": {
        "label": "Sneezing",
        "category": "respiratory",
        "keywords": ["sneezing", "sneezes", "fits of sneezing"],
    },
    "headache": {
        "label": "Headache",
        "category": "neurological",
        "keywords": ["headache", "head pain", "migraine", "my head hurts", "head aching", "throbbing head"],
    },
    "dizziness": {
        "label": "Dizziness",
        "category": "neurological",
        "keywords": ["dizzy", "dizziness", "lightheaded", "light headed", "vertigo",
                     "room spinning", "feeling faint", "unsteady"],
    },
    "nausea": {
        "label": "Nausea",
        "category": "gastrointestinal",
        "keywords": ["nausea", "nauseous", "feeling sick", "queasy", "sick to my stomach"],
    },
    "vomiting": {
        "label": "Vomiting",
        "category": "gastrointestinal",
        "keywords": ["vomiting", "vomit", "threw up", "throwing up", "being sick"],
    },
    "diarrhea": {
        "label": "Diarrhea",
        "category": "gastrointestinal",
        "keywords": ["diarrhea", "diarrhoea", "loose stools", "watery stools", "running to the toilet"],
    },
    "abdominal_pain": {
        "label": "Abdominal pain",
        "category": "gastrointestinal",
        "keywords": ["abdominal pain", "stomach pain", "stomach ache", "stomachache", "belly pain",
                     "stomach cramps", "cramping", "pain in my stomach", "gut pain",
                     "pain in my abdomen", "pain in my belly", "lower abdominal pain",
                     "upper abdominal pain", "tummy pain", "my stomach hurts",
                     "stomach is sore", "belly ache"],
    },
    "back_pain": {
        "label": "Back pain",
        "category": "musculoskeletal",
        "keywords": ["back pain", "lower back pain", "backache", "back ache", "pain in my back",
                     "my back hurts"],
    },
    "fatigue": {
        "label": "Fatigue",
        "category": "systemic",
        "keywords": ["fatigue", "tired", "exhausted", "exhaustion", "low energy", "no energy",
                     "weakness", "weak", "run down", "worn out", "malaise", "feeling tired"],
    },
    "joint_pain": {
        "label": "Joint pain",
        "category": "musculoskeletal",
        "keywords": ["joint pain", "joints ache", "aching joints", "my joints hurt", "knee pain",
                     "shoulder pain", "hip pain", "ankle pain"],
    },
    "muscle_pain": {
        "label": "Muscle pain",
        "category": "musculoskeletal",
        "keywords": ["muscle pain", "muscle ache", "aching muscles", "muscles hurt",
                     "body aches", "my muscles are sore"],
    },
    "rash": {
        "label": "Skin rash",
        "category": "dermatological",
        "keywords": ["rash", "skin rash", "hives", "blisters", "red spots", "spots on my skin"],
    },
    "itching": {
        "label": "Itching",
        "category": "dermatological",
        "keywords": ["itching", "itchy", "itches", "scratching", "won't stop itching"],
    },
    "urinary_pain": {
        "label": "Painful urination",
        "category": "urological",
        "keywords": ["burning when i urinate", "burning urination", "pain when urinating",
                     "stinging when i pee", "painful urination", "burning pee"],
    },
    "frequent_urination": {
        "label": "Frequent urination",
        "category": "urological",
        "keywords": ["frequent urination", "peeing often", "urinating frequently",
                     "going to the toilet constantly", "pee constantly", "urinating a lot"],
    },
    "ear_pain": {
        "label": "Ear pain",
        "category": "ent",
        "keywords": ["earache", "ear pain", "my ear hurts", "pain in my ear", "ears are sore"],
    },
    "eye_pain": {
        "label": "Eye pain",
        "category": "ophthalmological",
        "keywords": ["eye pain", "sore eye", "my eye hurts", "painful eye", "eyes are aching"],
    },
    "palpitations": {
        "label": "Palpitations",
        "category": "cardiovascular",
        "keywords": ["palpitations", "heart racing", "racing heart", "heart pounding",
                     "heart fluttering", "heart skipping", "pounding heart"],
    },
    "confusion": {
        "label": "Confusion",
        "category": "neurological",
        "keywords": ["confused", "confusion", "disoriented", "not making sense", "can't think clearly"],
    },
    "neck_stiffness": {
        "label": "Neck stiffness",
        "category": "neurological",
        "keywords": ["stiff neck", "neck stiffness", "can't move my neck", "neck is stiff"],
    },
    "loss_of_appetite": {
        "label": "Loss of appetite",
        "category": "systemic",
        "keywords": ["loss of appetite", "no appetite", "not hungry", "can't eat", "don't feel like eating"],
    },
    "night_sweats": {
        "label": "Night sweats",
        "category": "systemic",
        "keywords": ["night sweats", "sweating at night", "waking up drenched", "sweating heavily at night"],
    },
    "sweats": {
        "label": "Heavy sweats",
        "category": "systemic",
        "keywords": ["soaking the sheets", "sheets soaked", "sheets are soaked",
                     "soaked the sheets", "drenching sweats", "heavy sweats"],
    },
    "sore_eye": {
        "label": "Sore or red eye",
        "category": "ophthalmological",
        "keywords": ["red eye", "sore eye", "eye is red", "eye is sore", "eye red",
                     "watery eye", "eye watering", "watering eye", "eyes watering",
                     "eye is watering", "gritty eye", "eye irritation", "irritated eye"],
    },
    "swelling": {
        "label": "Swelling",
        "category": "systemic",
        "keywords": ["swollen", "swelling", "swollen up", "swelling up", "puffy",
                     "fluid retention", "edema", "oedema"],
    },
}

CATEGORY_TO_SYMPTOMS: Dict[str, List[str]] = {}
for _sid, _cfg in SYMPTOM_CATALOG.items():
    CATEGORY_TO_SYMPTOMS.setdefault(_cfg["category"], []).append(_sid)

# Stable illustration metadata: every symptom maps to a body region SVG on the
# frontend via its ID — never via display text. Regions match files under
# frontend/public/illustrations/.
ILLUSTRATION_REGIONS = {
    "head": "head.svg",
    "chest": "chest.svg",
    "abdomen": "abdomen.svg",
    "back": "back.svg",
    "limbs": "limbs.svg",
    "skin": "skin.svg",
    "eye": "eye.svg",
    "throat": "throat.svg",
    "urinary": "urinary.svg",
    "general": "general.svg",
}

SYMPTOM_ILLUSTRATION: Dict[str, Dict[str, str]] = {
    "headache": {"body_region": "head", "illustration_query": "medical illustration headache brain head pain"},
    "dizziness": {"body_region": "head", "illustration_query": "medical illustration dizziness inner ear balance"},
    "confusion": {"body_region": "head", "illustration_query": "medical illustration confusion brain neurological"},
    "neck_stiffness": {"body_region": "back", "illustration_query": "medical illustration stiff neck cervical spine"},
    "eye_pain": {"body_region": "eye", "illustration_query": "medical illustration eye pain anatomy"},
    "sore_eye": {"body_region": "eye", "illustration_query": "medical illustration red eye irritated eye"},
    "ear_pain": {"body_region": "head", "illustration_query": "medical illustration ear pain ear anatomy"},
    "sore_throat": {"body_region": "throat", "illustration_query": "medical illustration sore throat tonsils"},
    "runny_nose": {"body_region": "head", "illustration_query": "medical illustration runny nose nasal congestion"},
    "sneezing": {"body_region": "head", "illustration_query": "medical illustration sneezing nose allergies"},
    "cough": {"body_region": "chest", "illustration_query": "medical illustration cough lungs respiratory system"},
    "breathing_difficulty": {"body_region": "chest", "illustration_query": "medical illustration lungs breathing difficulty respiratory"},
    "wheezing": {"body_region": "chest", "illustration_query": "medical illustration wheezing airways lungs"},
    "chest_pain": {"body_region": "chest", "illustration_query": "medical illustration chest pain heart lungs anatomy"},
    "palpitations": {"body_region": "chest", "illustration_query": "medical illustration heart palpitations cardiac"},
    "abdominal_pain": {"body_region": "abdomen", "illustration_query": "medical illustration abdominal pain digestive system stomach intestines"},
    "nausea": {"body_region": "abdomen", "illustration_query": "medical illustration nausea stomach"},
    "vomiting": {"body_region": "abdomen", "illustration_query": "medical illustration vomiting stomach"},
    "diarrhea": {"body_region": "abdomen", "illustration_query": "medical illustration diarrhea intestines bowel"},
    "back_pain": {"body_region": "back", "illustration_query": "medical illustration back pain spine muscles"},
    "joint_pain": {"body_region": "limbs", "illustration_query": "medical illustration joint pain knee joints"},
    "muscle_pain": {"body_region": "limbs", "illustration_query": "medical illustration muscle pain body aches"},
    "urinary_pain": {"body_region": "urinary", "illustration_query": "medical illustration urinary tract bladder pain"},
    "frequent_urination": {"body_region": "urinary", "illustration_query": "medical illustration bladder frequent urination"},
    "rash": {"body_region": "skin", "illustration_query": "medical illustration skin rash dermatology"},
    "itching": {"body_region": "skin", "illustration_query": "medical illustration itchy skin scratching"},
    "fever": {"body_region": "general", "illustration_query": "medical illustration fever thermometer elevated temperature"},
    "chills": {"body_region": "general", "illustration_query": "medical illustration chills shivering fever"},
    "sweats": {"body_region": "general", "illustration_query": "medical illustration heavy sweats night sweats"},
    "night_sweats": {"body_region": "general", "illustration_query": "medical illustration night sweats sleeping"},
    "fatigue": {"body_region": "general", "illustration_query": "medical illustration fatigue tiredness exhaustion"},
    "loss_of_appetite": {"body_region": "general", "illustration_query": "medical illustration loss of appetite"},
}

# Symptoms without an explicit entry fall back to their category's region.
_CATEGORY_DEFAULT_REGION = {
    "neurological": "head",
    "ophthalmological": "eye",
    "ent": "throat",
    "respiratory": "chest",
    "cardiovascular": "chest",
    "gastrointestinal": "abdomen",
    "urological": "urinary",
    "musculoskeletal": "limbs",
    "dermatological": "skin",
    "systemic": "general",
}


def illustration_for(symptom_id: str) -> Dict[str, str]:
    """Return {body_region, illustration_query, image_file} for a symptom ID.

    Prefers the downloaded medical-image library (app/static/images/) when a
    stable mapping exists; otherwise falls back to the regional SVGs served
    from frontend/public/illustrations/.
    """
    entry = SYMPTOM_ILLUSTRATION.get(symptom_id)
    if entry:
        region = entry["body_region"]
        query = entry["illustration_query"]
    else:
        category = SYMPTOM_CATALOG.get(symptom_id, {}).get("category", "systemic")
        region = _CATEGORY_DEFAULT_REGION.get(category, "general")
        label = SYMPTOM_CATALOG.get(symptom_id, {}).get("label", symptom_id.replace("_", " "))
        query = f"medical illustration {label.lower()} {category}"

    # Prefer the downloaded library (full URL path); fall back to region file.
    library_url = image_manifest.image_for_symptom(symptom_id)
    image_file = library_url or ILLUSTRATION_REGIONS.get(region, "general.svg")
    return {
        "body_region": region,
        "illustration_query": query,
        "image_file": image_file,
        "image_source": "library" if library_url else "region",
    }


def symptom_details(symptom_ids: List[str]) -> List[Dict[str, Any]]:
    """Full per-symptom metadata for the frontend (stable ID, label, category, illustration)."""
    details = []
    for sid in symptom_ids:
        cfg = SYMPTOM_CATALOG.get(sid)
        if not cfg:
            continue
        illus = illustration_for(sid)
        details.append({
            "id": sid,
            "label": cfg["label"],
            "category": cfg["category"],
            "body_region": illus["body_region"],
            "illustration_query": illus["illustration_query"],
            "image_file": illus["image_file"],
            "image_source": illus.get("image_source", "region"),
        })
    return details

NEGATION_TERMS = [
    "no ", "not ", "none", "without", "denies", "deny ", "denied", "never", "dont ",
    "don't", "do not", "doesn't", "does not", "isn't", "is not", "aren't", "are not",
    "wasn't", "was not", "weren't", "werere not", "no signs of", "no symptoms of",
    "haven't had", "have not had", "no longer", "free of", "resolved", "gone away",
]

_NEGATION_RE = re.compile(
    r"(?i)\b(no|not|none|without|denies|deny|denied|never|don't|do not|doesn't|does not|"
    r"isn't|is not|aren't|are not|wasn't|was not|weren't|were not|no signs of|no symptoms of|"
    r"haven't had|have not had|no longer|free of)\b[^.;!?]{0,40}$"
)

EMERGENCY_PATTERNS = [
    (r"(?i)(severe|crushing|pressure).{0,30}chest.{0,20}(pain|discomfort)", "chest_pain_emergency"),
    (r"(?i)chest.{0,30}(crushing|severe|pressure).{0,20}(pain|pressure|discomfort)", "chest_pain_emergency"),
    (r"(?i)(crushing|severe|pressure).{0,20}(pain|pressure).{0,30}chest", "chest_pain_emergency"),
    (r"(?i)can'?t\s+breathe|can\s*not\s+breathe|can'?t\s+catch\s+breath|unable\s+to\s+breathe|"
     r"struggling\s+to\s+breathe|gasping\s+for\s+air", "respiratory_distress"),
    (r"(?i)(sudden|numbness).{0,30}(face|arm|leg|one\s+side)", "stroke_symptoms"),
    (r"(?i)(left|right|one)\s+(side|arm|leg).{0,30}(weak|numb|heavy|dead|droop)", "stroke_symptoms"),
    (r"(?i)(face|facial).{0,20}(droop|numb|weak)|droop(?:ing)?\s+(?:on\s+)?(?:one\s+)?side",
     "stroke_symptoms"),
    (r"(?i)sudden(?:ly)?.{0,25}(weakness|numbness|can'?t\s+(?:move|speak))", "stroke_symptoms"),
    (r"(?i)(severe|worst).{0,20}headache", "severe_headache"),
    (r"(?i)(unconscious|passed\s+out|fainted|not\s+responding)", "loss_of_consciousness"),
    (r"(?i)feel(?:ing)?\s+(?:faint|light\s*headed|lightheaded)|blacking\s+out|nearly\s+passed\s+out",
     "loss_of_consciousness"),
    (r"(?i)(?:vomit|vomiting|throw(?:ing)?\s+up).{0,20}blood|blood\s+in\s+(?:my\s+)?vomit|"
     r"cough(?:ing)?\s+up\s+blood|blood\s+in\s+(?:my\s+)?(?:phlegm|sputum)", "severe_bleeding"),
    (r"(?i)(seizure|convulsion|fit|fitting)", "seizure"),
    (r"(?i)(swallow|swallowed).{0,20}(chemical|cleaning|poison|detergent|bleach)", "chemical_exposure"),
    (r"(?i)(blood|bleeding).{0,20}(heavy|severe|cannot\s+stop|gushing)", "severe_bleeding"),
    (r"(?i)blood.{0,20}(pouring|spurting|gushing)|won'?t\s+stop.{0,20}(bleed|blood)|"
     r"bleed(?:ing)?.{0,20}(won'?t|will\s+not)\s+stop|uncontrolled\s+bleeding|"
     r"bleeding.{0,20}(profusely|heavily)", "severe_bleeding"),
    (r"(?i)(suicid|self[- ]?harm|kill\s+myself|end\s+my\s+life)", "mental_health_crisis"),
    (r"(?i)(allergic|anaphyla).{0,20}(reaction|swelling\s+of\s+(throat|tongue|face))", "anaphylaxis"),
    (r"(?i)(lips?|tongue|face|throat|mouth).{0,25}swelling\s+up|swelling\s+up.{0,20}(lips?|tongue|face|throat)",
     "anaphylaxis"),
    (r"(?i)(throat|tongue|lips).{0,25}(closing|swollen|tight)", "anaphylaxis"),
    (r"(?i)(severe|bad).{0,20}(burn|scald)", "severe_burn"),
    (r"(?i)(eye|eyes).{0,20}(chemical|cleaning|bleach|acid)", "chemical_eye_exposure"),
    (r"(?i)(got|gotting|get).{0,15}(chemical|cleaning|bleach).{0,15}(eye|eyes)", "chemical_eye_exposure"),
    (r"(?i)(chemical|cleaning).{0,15}(liquid|substance).{0,15}(eye|eyes)", "chemical_eye_exposure"),
    (r"(?i)(into|in).{0,10}(eye|eyes).{0,20}(chemical|cleaning|bleach|liquid)", "chemical_eye_exposure"),
    (r"(?i)accidentally.{0,20}(chemical|cleaning|bleach).{0,20}(eye|in\s+eye)", "chemical_eye_exposure"),
    (r"(?i)stuck\s+in\s+(?:my\s+|the\s+)?(?:throat|airway|windpipe)|chok(?:e|ing)|"
     r"can'?t\s+(?:get\s+)?(?:any\s+)?air|block(?:ed|ing).{0,15}(?:throat|airway)", "airway_obstruction"),
]

ONSET_PATTERNS = [
    (r"(?i)(?:since|from|for)\s+(yesterday|today|last\s+(?:night|week|month|year))", "onset_recent"),
    (r"(?i)(\d+)\s+(day|days|week|weeks|month|months|year|years)\s+(?:now|ago|for)", "onset_duration"),
    (r"(?i)(?:started|began|came\s+on)\s+(?:about\s+)?(\d+)\s+(day|days|week|weeks|month|months)", "onset_duration"),
    (r"(?i)(?:since|for)\s+(?:the\s+)?(?:last\s+)?(\d+)\s+(day|days|week|weeks|month|months)", "onset_duration"),
    (r"(?i)(?:aching|aching|hurting).{0,10}for\s+(\d+)\s+(day|days|week|weeks|month|months)", "onset_duration"),
    (r"(?i)since\s+(morning|afternoon|evening|last\s+night|today)", "onset_recent"),
    (r"(?i)(?:sudden|suddenly|acute|abrupt)", "onset_sudden"),
    (r"(?i)(?:gradual|gradually|slowly|over\s+time)", "onset_gradual"),
    (r"(?i)(?:constant|continuous|always|nonstop|persistent)", "frequency_constant"),
    (r"(?i)(?:intermittent|on\s+and\s+off|comes\s+and\s+goes|sometimes|occasional)", "frequency_intermittent"),
]

TRIGGER_PATTERNS = [
    (r"(?i)(?:when|while|upon|after)\s+(I\s+)?(?:walking|walk|climbing|climb|exertion|exercise|activity|movement|upstairs|downstairs)", "physical_exertion"),
    (r"(?i)(?:when|while)\s+(eating|after\s+eating|after\s+meals|before\s+meals)", "relation_to_meals"),
    (r"(?i)(?:when|while)\s+(lying\s+down|sleeping|at\s+night)", "positional"),
    (r"(?i)(?:when|while)\s+(standing|getting\s+up|sitting\s+up)", "positional"),
    (r"(?i)(?:triggered|caused|worsened)\s+by", "trigger_present"),
    (r"(?i)(?:looking\s+at|reading|screen|phone|computer)", "visual_strain"),
    (r"(?i)(?:cold|hot|weather|temperature)", "environmental"),
    (r"(?i)(?:stress|anxious|worried|emotional)", "stress_related"),
    (r"(?i)(?:after\s+taking|since\s+starting|medication|tablet|medicine|drug)", "medication_related"),
]

SEVERITY_PATTERNS = [
    (r"(?i)(?:severe|extreme|intolerable|unbearable|worst|terrible|horrible|10\s*(?:out\s+of|/)\s*10)", "severe"),
    (r"(?i)(?:moderate|noticeable|significant|fairly\s+bad|pretty\s+bad|7|8|9)\s*(?:out\s+of|/)\s*10", "moderate"),
    (r"(?i)(?:mild|slight|minor|little|barely|1|2|3)\s*(?:out\s+of|/)\s*10", "mild"),
    (r"(?i)(?:can'?t\s+(?:tolerate|stand|bear))", "severe"),
]

PROGRESSION_PATTERNS = [
    (r"(?i)(?:off\s+and\s+on|on\s+and\s+off|comes?\s+and\s+goes?|some\s+days.{0,30}others|"
     r"var(?:y|ies|ying)|up\s+and\s+down|fluctuat|alternat(?:ing|es).{0,15}(?:better|worse)|"
     r"better(?:\s+some|\s+on|\s+then).{0,30}worse|worse(?:\s+some|\s+on|\s+then).{0,30}better)",
     "fluctuating"),
    (r"(?i)(?:getting\s+worse|worsening|increasing|deteriorating|more\s+(?:severe|intense|frequent)|much\s+worse|worse)", "worsening"),
    (r"(?i)(?:getting\s+better|improving|decreasing|lessening|subsiding|fading|better|going\s+away)", "improving"),
    (r"(?i)(?:same|stable|unchanged|no\s+change|constant|consistent|about\s+the\s+same)", "stable"),
]

SEVERITY_WORD_PATTERNS = [
    ("severe", r"(?i)\b(?:severe|extreme|intolerable|unbearable|worst|terrible|horrible)\b"),
    ("moderate", r"(?i)\b(?:moderate|moderately|noticeable|significant|fairly\s+bad|pretty\s+bad)\b"),
    ("mild", r"(?i)\b(?:mild|slight|minor|barely)\b"),
]

_SEVERITY_NAMED = {
    "severe": "severe", "extreme": "severe", "intolerable": "severe",
    "unbearable": "severe", "worst": "severe", "terrible": "severe", "horrible": "severe",
    "moderate": "moderate", "moderately": "moderate", "noticeable": "moderate",
    "significant": "moderate", "fairly bad": "moderate", "pretty bad": "moderate",
    "mild": "mild", "slight": "mild", "minor": "mild", "barely": "mild",
}

WORD_NUMBERS = {
    'one': 1, 'two': 2, 'three': 3, 'four': 4, 'five': 5,
    'six': 6, 'seven': 7, 'eight': 8, 'nine': 9, 'ten': 10,
    'twenty': 20, 'thirty': 30,
}


def _extract_onset(text: str) -> Dict[str, Any]:
    lower = text.lower()
    result = {"onset": None, "duration_text": None, "frequency": None}

    duration_match = re.search(r"(\d+)\s*(day|days|week|weeks|month|months|year|years)", lower)
    if not duration_match:
        for word, num in WORD_NUMBERS.items():
            word_match = re.search(rf"{word}\s+(day|days|week|weeks|month|months|year|years)", lower)
            if word_match:
                duration_match = type('Match', (), {'group': lambda self, n, _n=num, _m=word_match: str(_n) if n == 1 else _m.group(n - 1)})()
                break

    if duration_match:
        num_str = duration_match.group(1)
        try:
            num = int(num_str)
        except ValueError:
            num = WORD_NUMBERS.get(num_str, 1)
        unit = duration_match.group(2)
        result["duration_text"] = f"{num} {unit}"
        if "week" in unit:
            result["onset"] = f"{num} weeks ago"
        elif "month" in unit:
            result["onset"] = f"{num} months ago"
        elif "year" in unit:
            result["onset"] = f"{num} years ago"
        else:
            result["onset"] = f"{num} days ago"

    if "yesterday" in lower:
        result["onset"] = "yesterday"
        if not result["duration_text"]:
            result["duration_text"] = "1 day"
    elif "today" in lower:
        result["onset"] = "today"
        if not result["duration_text"]:
            result["duration_text"] = "less than 1 day"
    elif "last night" in lower:
        result["onset"] = "last night"
        if not result["duration_text"]:
            result["duration_text"] = "< 1 day"

    morning_match = re.search(r"(?i)since\s+(morning|afternoon|evening)", lower)
    if morning_match:
        time_of_day = morning_match.group(1)
        result["onset"] = f"since {time_of_day}"
        if not result["duration_text"]:
            result["duration_text"] = "< 1 day"

    if re.search(r"(?i)sudden|suddenly|acute|abrupt", lower):
        result["onset"] = result["onset"] or "sudden onset"
        result["onset_qualifier"] = "sudden"
    elif re.search(r"(?i)gradual|gradually|over\s+time", lower):
        result["onset_qualifier"] = "gradual"

    if re.search(r"(?i)constant|continuous|always|nonstop|persistent", lower):
        result["frequency"] = "constant"
    elif re.search(r"(?i)intermittent|on\s+and\s+off|comes\s+and\s+goes|sometimes", lower):
        result["frequency"] = "intermittent"

    return result


def extract_duration_days(text: str) -> Optional[int]:
    """Normalize a duration expression into whole days. Returns None if not found."""
    # Strip age expressions first so "34 years old" is never read as a duration.
    cleaned = re.sub(r"(?i)\b\d{1,3}\s*[-\s]?\s*years?\s*old\b", " ", text)
    cleaned = re.sub(r"(?i)\b(?:i'?m|i\s+am|age|aged|my\s+age\s+is)\s+\d{1,3}\b", " ", cleaned)
    lower = " " + cleaned.lower() + " "

    m = re.search(r"(\d+)\s*(hour|hours|hr|hrs)\b", lower)
    if m:
        hours = int(m.group(1))
        return max(1, round(hours / 24)) if hours >= 24 else 1

    m = re.search(r"(\d+)\s*(minute|minutes|min|mins)\b", lower)
    if m:
        return 1

    m = re.search(r"(\d+)\s*(day|days)\b", lower)
    if m:
        return int(m.group(1))

    for word, num in WORD_NUMBERS.items():
        if re.search(rf"\b{word}\s+days?\b", lower):
            return num

    m = re.search(r"(\d+)\s*(week|weeks)\b", lower)
    if m:
        return int(m.group(1)) * 7
    m = re.search(r"\b(\d+)\s*(month|months)\b", lower)
    if m:
        return int(m.group(1)) * 30
    # "years" only counts as a duration when clearly tied to symptoms.
    m = re.search(r"(?i)(?:for|since|symptoms?|it|they|this)\s+(?:the\s+)?(?:last\s+)?(\d+)\s*years?\b", lower)
    if m:
        return int(m.group(1)) * 365

    for word, num in (("week", 7), ("month", 30), ("year", 365)):
        if re.search(rf"\b(a|one)\s+{word}\b", lower):
            return num
    if re.search(r"\b(couple|two)\s+(?:of\s+)?days?\b", lower):
        return 2

    if "day before yesterday" in lower:
        return 2
    if "yesterday" in lower:
        return 1
    if "last night" in lower or re.search(r"\b(earlier|this)\s+today\b", lower):
        return 1
    if "today" in lower:
        return 1
    if "last week" in lower:
        return 7
    if "few days" in lower or "several days" in lower:
        return 3
    if "few weeks" in lower or "several weeks" in lower:
        return 21

    return None


def _extract_severity(text: str) -> str:
    lower = text.lower()

    # Numeric pain scale first: "7 out of 10" / "7/10".
    num = re.search(r"\b(\d{1,2})\s*(?:out\s*of|/)\s*10\b", lower)
    if num:
        value = int(num.group(1))
        if value >= 7:
            return "severe"
        if value >= 4:
            return "moderate"
        return "mild"

    # Corrections such as "it's severe not mild" — the first term is the true answer.
    correction = re.search(
        r"(?i)\b(mild|moderate|severe|extreme|slight|minor|intolerable|unbearable)\b"
        r"[^.,;]{0,25}\bnot\b[^.,;]{0,25}\b(mild|moderate|severe)\b",
        lower,
    )
    if correction:
        return _SEVERITY_NAMED.get(correction.group(1).lower(), "moderate")

    # Otherwise the last mentioned severity wins ("it was mild, now severe" -> severe),
    # skipping negated mentions such as "not severe".
    chosen = None
    for _, pattern in SEVERITY_WORD_PATTERNS:
        for match in re.finditer(pattern, lower):
            prefix = lower[max(0, match.start() - 5):match.start()]
            if re.search(r"(?i)\b(?:not|n'?t|no)\s*$", prefix):
                continue
            if chosen is None or match.start() >= chosen[0]:
                word = match.group(0).lower().strip()
                chosen = (match.start(), _SEVERITY_NAMED.get(word, "moderate"))
    if chosen:
        return chosen[1]
    return "not_specified"


def _extract_progression(text: str) -> str:
    lower = text.lower()
    for pattern, progression in PROGRESSION_PATTERNS:
        if re.search(pattern, lower):
            return progression
    return "not_specified"


def _extract_triggers(text: str) -> List[str]:
    lower = text.lower()
    triggers = []
    trigger_descriptions = {
        "physical_exertion": "physical activity",
        "relation_to_meals": "relation to meals",
        "positional": "position change",
        "visual_strain": "visual/ screen use",
        "environmental": "environmental factors",
        "stress_related": "stress/emotional",
        "medication_related": "medication use",
    }
    for pattern, trigger_type in TRIGGER_PATTERNS:
        if re.search(pattern, lower):
            desc = trigger_descriptions.get(trigger_type, trigger_type)
            if desc not in triggers:
                triggers.append(desc)
    return triggers


def _extract_body_location(text: str) -> List[str]:
    lower = text.lower()
    locations = []
    location_terms = {
        "head": [r"\bhead\b", r"\bscalp\b", r"\bforehead\b", r"\btemple\b"],
        "face": [r"\bface\b", r"\bfacial\b", r"\bjaw\b", r"\bcheek\b"],
        "eye": [r"\beye\b", r"\beyes\b", r"\bvision\b", r"\bseeing\b"],
        "ear": [r"\bear\b", r"\bears\b", r"\bhearing\b"],
        "nose": [r"\bnose\b", r"\bnasal\b", r"\bsinus\b"],
        "throat": [r"\bthroat\b", r"\bpharynx\b", r"\bswallow\b"],
        "neck": [r"\bneck\b", r"\bcervical\b"],
        "chest": [r"\bchest\b", r"\bthorax\b", r"\bbreast\b"],
        "back": [r"\bback\b", r"\bspine\b", r"\bspinal\b", r"\blumbar\b"],
        "abdomen": [r"\bstomach\b", r"\babdomen\b", r"\bbelly\b", r"\bgut\b"],
        "pelvis": [r"\bpelvis\b", r"\bpelvic\b", r"\bgroin\b"],
        "arm": [r"\barm\b", r"\bshoulder\b", r"\belbow\b", r"\bwrist\b", r"\bhand\b", r"\bfingers?\b"],
        "leg": [r"\bleg\b", r"\bthigh\b", r"\bknee\b", r"\bankle\b", r"\bfoot\b", r"\btoes?\b", r"\bcalf\b"],
        "skin": [r"\bskin\b", r"\brash\b"],
        "joints": [r"\bjoints?\b"],
        "urinary": [r"\burin", r"\bpee\b", r"\bbladder\b", r"\bkidney\b"],
        "dental": [r"\btooth\b", r"\bteeth\b", r"\bgums?\b", r"\bdental\b", r"\bmouth\b"],
    }
    for location, terms in location_terms.items():
        for term in terms:
            if re.search(term, lower):
                locations.append(location)
                break
    return locations


def _detect_emergency(text: str) -> List[Dict[str, str]]:
    lower = text.lower()
    emergencies = []
    emergency_descriptions = {
        "chest_pain_emergency": "Severe chest pain — possible cardiac emergency",
        "respiratory_distress": "Inability to breathe — respiratory emergency",
        "stroke_symptoms": "Sudden one-sided neurological symptoms — possible stroke",
        "severe_headache": "Severe headache — requires urgent evaluation",
        "loss_of_consciousness": "Loss of consciousness — emergency",
        "seizure": "Seizure activity — emergency",
        "chemical_exposure": "Chemical/poison exposure — urgent",
        "severe_bleeding": "Severe bleeding — urgent",
        "mental_health_crisis": "Mental health crisis — immediate support needed",
        "anaphylaxis": "Possible allergic reaction/anaphylaxis — emergency",
        "airway_obstruction": "Blocked airway / choking — emergency",
        "severe_burn": "Severe burn — urgent care needed",
        "chemical_eye_exposure": "Chemical eye exposure — urgent irrigation needed",
    }
    seen = set()
    for pattern, emergency_type in EMERGENCY_PATTERNS:
        if emergency_type in seen:
            continue
        if re.search(pattern, lower):
            seen.add(emergency_type)
            emergencies.append({
                "type": emergency_type,
                "description": emergency_descriptions.get(emergency_type, "Emergency detected"),
            })
    return emergencies


def _is_negated(text: str, match_start: int) -> bool:
    window = text[max(0, match_start - 30):match_start]
    # "no fever but cough" / "no cough, just fever" — a conjunction or restrictor
    # resets the negation scope so only the immediately-preceding symptom is negated.
    if re.search(r"(?i)\b(but|yet|although|though|however|except|just|only|"
                 r"still|though|merely|simply)\b[^a-z0-9]*$", window):
        return False
    return bool(_NEGATION_RE.search(window))


HURTS_MAP = {
    "stomach": "abdominal_pain", "tummy": "abdominal_pain", "belly": "abdominal_pain",
    "head": "headache", "back": "back_pain", "throat": "sore_throat",
    "ear": "ear_pain", "eye": "eye_pain", "chest": "chest_pain",
    "knee": "joint_pain", "shoulder": "joint_pain", "hip": "joint_pain",
    "ankle": "joint_pain", "joint": "joint_pain", "joints": "joint_pain",
    "muscle": "muscle_pain", "muscles": "muscle_pain", "arm": "muscle_pain",
    "leg": "muscle_pain", "neck": "muscle_pain",
}


def extract_symptoms(text: str) -> Tuple[List[str], List[str]]:
    """Extract canonical symptom ids with negation handling.

    Returns (positive_symptom_ids, negative_symptom_ids).
    """
    lower = text.lower()
    positives: List[str] = []
    negatives: List[str] = []

    for symptom_id, config in SYMPTOM_CATALOG.items():
        for keyword in config["keywords"]:
            start = 0
            found = False
            while True:
                idx = lower.find(keyword, start)
                if idx == -1:
                    break
                found = True
                if _is_negated(lower, idx):
                    if symptom_id not in negatives:
                        negatives.append(symptom_id)
                else:
                    if symptom_id not in positives:
                        positives.append(symptom_id)
                start = idx + len(keyword)
            if found:
                break

    # "<body part> hurts" phrasing, e.g. "my ear that hurts".
    for match in re.finditer(r"\b([a-z]+)\s+(?:that\s+)?hurts\b", lower):
        target = HURTS_MAP.get(match.group(1))
        if target and not _is_negated(lower, match.start()):
            if target not in positives:
                positives.append(target)

    for sid in list(positives):
        if sid in negatives:
            positives.remove(sid)

    return positives, negatives


def _classify_categories(symptom_ids: List[str], text: str) -> List[str]:
    """Complaint categories derived from matched symptoms, with keyword fallback."""
    lower = text.lower()
    categories: Dict[str, int] = {}

    for sid in symptom_ids:
        cat = SYMPTOM_CATALOG.get(sid, {}).get("category")
        if cat:
            categories[cat] = categories.get(cat, 0) + 2

    if not categories:
        for category, config in COMPLAINT_CATEGORIES.items():
            score = 0
            for kw in config["keywords"]:
                # Word-boundary match so "years" does not match the keyword "ear".
                if re.search(r"\b" + re.escape(kw.strip()), lower):
                    score += 1
            if score > 0:
                categories[category] = score

    if not categories:
        return ["general"]

    sorted_cats = sorted(categories.items(), key=lambda x: x[1], reverse=True)
    return [c[0] for c in sorted_cats]


def _extract_clinical_info(text: str) -> Dict[str, Any]:
    positive, negative = extract_symptoms(text)

    info = {
        "symptoms": positive,
        "negative_symptoms": negative,
        "complaint_categories": [],
        "body_locations": [],
        "onset": _extract_onset(text),
        "severity": _extract_severity(text),
        "progression": _extract_progression(text),
        "triggers": _extract_triggers(text),
        "associated_symptoms": [],
        "emergency_indicators": _detect_emergency(text),
        "user_intent": "symptom_description",
        "raw_text": text,
    }

    intent_patterns = [
        (r"(?i)(?:what|how)\s+(?:should|can|do)\s+(?:i|we)\s+(?:do|treat|manage)", "seeking_advice"),
        (r"(?i)(?:is\s+it\s+serious|how\s+serious|should\s+i\s+(?:be\s+worried|go\s+to|see))", "seeking_reassurance"),
        (r"(?i)(?:why\s+(?:does|do|is|did)|what\s+causes|reason\s+for)", "seeking_explanation"),
        (r"(?i)(?:can\s+you\s+(?:tell|help|explain))", "seeking_information"),
        (r"(?i)(?:i\s+(?:already|went|visited|saw).*(?:doctor|hospital|clinic))", "reporting_visit"),
        (r"(?i)(?:after\s+taking|since\s+(?:taking|starting).*(?:medicine|tablet|medication|drug))", "medication_concern"),
    ]
    for pattern, intent in intent_patterns:
        if re.search(pattern, text.lower()):
            info["user_intent"] = intent
            break

    info["complaint_categories"] = _classify_categories(positive, text)
    info["body_locations"] = _extract_body_location(text)

    return info


def _generate_follow_ups(extracted: Dict[str, Any]) -> List[str]:
    emergencies = extracted.get("emergency_indicators", [])

    if emergencies:
        return [
            f"EMERGENCY: {emergencies[0]['description']}. Do you need me to help you find emergency services?",
            "Please describe your current symptoms in more detail.",
        ]

    follow_ups = []
    categories = extracted.get("complaint_categories", ["general"])
    for cat in categories[:2]:
        cat_config = COMPLAINT_CATEGORIES.get(cat, {})
        for q in cat_config.get("follow_ups", [])[:3]:
            if q not in follow_ups:
                follow_ups.append(q)

    onset = extracted.get("onset", {})
    if not onset.get("onset"):
        follow_ups.append("When did this start?")

    severity = extracted.get("severity")
    if severity == "not_specified":
        follow_ups.append("On a scale of 1-10, how severe would you say this is?")

    progression = extracted.get("progression")
    if progression == "not_specified":
        follow_ups.append("Is this getting better, worse, or staying the same?")

    intent = extracted.get("user_intent", "")
    if intent in ("seeking_advice", "seeking_reassurance", "seeking_explanation"):
        follow_ups.insert(0, "Can you describe the specific symptoms you are experiencing so I can better assist you?")

    return follow_ups[:5]


def _build_missing_information(text: str, extracted: Dict[str, Any]) -> List[str]:
    """Only surface missing items that are actually relevant to this complaint."""
    missing = []
    symptoms = extracted.get("symptoms", [])
    lower = text.lower()

    if not symptoms and not extracted.get("body_locations"):
        missing.append("which symptoms you are experiencing")

    if not extracted.get("onset", {}).get("onset"):
        missing.append("when your symptoms started")

    if extracted.get("severity") == "not_specified":
        missing.append("how severe your symptoms are")

    if extracted.get("progression") == "not_specified":
        missing.append("whether symptoms are improving, worsening, or unchanged")

    pain_like = {"chest_pain", "abdominal_pain", "back_pain", "joint_pain", "muscle_pain",
                 "headache", "ear_pain", "eye_pain", "rash"}
    if pain_like & set(symptoms) and not extracted.get("body_locations"):
        missing.append("where exactly the pain is")

    categories = extracted.get("complaint_categories", [])
    if set(categories) & {"respiratory", "cardiovascular", "systemic"}:
        if "fever" not in symptoms and "fever" not in extracted.get("negative_symptoms", []) \
                and not any(k in lower for k in ["fever", "temperature", "chills"]):
            missing.append("whether you have a fever")

    return missing


def extract_clinical_info(text: str) -> Dict[str, Any]:
    """Open-ended clinical information extraction from natural language."""
    extracted = _extract_clinical_info(text)
    follow_ups = _generate_follow_ups(extracted)

    symptom_ids = extracted.get("symptoms", [])
    symptom_labels = [SYMPTOM_CATALOG[s]["label"] for s in symptom_ids if s in SYMPTOM_CATALOG]
    negative_ids = extracted.get("negative_symptoms", [])
    negative_labels = [SYMPTOM_CATALOG[s]["label"] for s in negative_ids if s in SYMPTOM_CATALOG]

    missing = _build_missing_information(text, extracted)

    return {
        "symptoms": [
            {"id": s, "label": SYMPTOM_CATALOG[s]["label"], "category": SYMPTOM_CATALOG[s]["category"]}
            for s in symptom_ids if s in SYMPTOM_CATALOG
        ],
        "symptom_ids": symptom_ids,
        "symptom_labels": symptom_labels,
        "negative_symptoms": [
            {"id": s, "label": SYMPTOM_CATALOG[s]["label"]} for s in negative_ids
        ],
        "negative_symptom_ids": negative_ids,
        "structured_symptoms": symptom_ids,
        "clinical_info": extracted,
        "follow_up_questions": follow_ups,
        "missing_information": missing,
        "complaint_categories": extracted.get("complaint_categories", []),
        "emergency_indicators": extracted.get("emergency_indicators", []),
        "user_intent": extracted.get("user_intent", "symptom_description"),
    }


def symptom_label(symptom_id: str) -> str:
    return SYMPTOM_CATALOG.get(symptom_id, {}).get("label", symptom_id.replace("_", " ").title())
