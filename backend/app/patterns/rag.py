from typing import Dict, Any, List, Set
import json
import os
import re

KNOWLEDGE_BASE_PATH = os.path.join(
    os.path.dirname(os.path.dirname(__file__)), "..", "data", "medical_knowledge.json"
)

SCORING_METHOD = (
    "retrieval_score = (matching search terms) / (total search terms). "
    "Term matching is exact keyword overlap against the local knowledge base; "
    "no semantic or vector search is used. Documents below the minimum threshold "
    "are not returned."
)

MIN_SCORE = 0.25
STRONG_SCORE = 0.5
MIN_MATCHED_TERMS = 1

STOPWORDS = {
    "a", "an", "and", "the", "of", "in", "on", "for", "with", "to", "is", "are",
    "or", "at", "by", "as", "it", "my", "i", "me", "you", "we", "be", "this",
    "that", "from", "have", "has", "had", "not", "no", "do", "does", "symptoms",
    "symptom", "complaint", "general", "plus",
}

QUERY_EXPANSION = {
    "breathing_difficulty": ["breathing", "difficulty", "dyspnea", "breathless", "breath"],
    "chest_pain": ["chest", "pain"],
    "runny_nose": ["runny", "nose", "nasal", "congestion"],
    "sore_throat": ["sore", "throat"],
    "abdominal_pain": ["abdominal", "pain", "stomach", "cramps"],
    "urinary_pain": ["urination", "urinary", "pain", "burning"],
    "frequent_urination": ["frequent", "urination"],
    "muscle_pain": ["muscle", "pain"],
    "joint_pain": ["joint", "pain"],
    "loss_of_appetite": ["appetite"],
    "night_sweats": ["sweats"],
    "back_pain": ["back", "pain"],
    "palpitations": ["palpitations", "heart"],
    "neck_stiffness": ["neck", "stiffness"],
}


def _load_knowledge_base() -> List[Dict[str, Any]]:
    try:
        with open(KNOWLEDGE_BASE_PATH, "r", encoding="utf-8") as f:
            return json.load(f)
    except (FileNotFoundError, json.JSONDecodeError):
        return []


def _terms(text: str) -> Set[str]:
    words = re.findall(r"[a-z]+", (text or "").lower())
    return {w for w in words if w not in STOPWORDS and len(w) > 2}


def build_query_terms(query: str, symptoms: List[str] = None,
                      labels: List[str] = None) -> List[str]:
    """Assemble the search terms used for retrieval, with symptom expansion."""
    terms: Set[str] = set()
    terms |= _terms(query)
    for label in labels or []:
        terms |= _terms(label)
    for symptom in symptoms or []:
        symptom_id = symptom.replace(" ", "_")
        if symptom_id in QUERY_EXPANSION:
            for token in QUERY_EXPANSION[symptom_id]:
                terms |= _terms(token)
        else:
            terms |= _terms(symptom_id.replace("_", " "))
    return sorted(terms)


def _doc_terms(doc: Dict[str, Any]) -> Set[str]:
    terms: Set[str] = set()
    for keyword in doc.get("keywords", []):
        terms |= _terms(keyword)
    terms |= _terms(doc.get("title", ""))
    terms |= _terms(doc.get("source", ""))
    return terms


class MedicalKnowledgeRetriever:
    """RAG Pattern: Retrieves relevant medical documents for a query.

    Documents below MIN_SCORE are treated as not relevant and are not returned.
    """

    def __init__(self):
        self.documents = _load_knowledge_base()

    def retrieve(self, query: str, symptoms: List[str] = None,
                 labels: List[str] = None, top_k: int = 3) -> Dict[str, Any]:
        query_terms = build_query_terms(query, symptoms, labels)

        if not query_terms:
            return {
                "query": query,
                "documents": [],
                "total_retrieved": 0,
                "status": "no_search_terms",
                "message": "No searchable terms were derived from the assessment.",
                "scoring_method": SCORING_METHOD,
                "search_terms": [],
            }

        scored = []
        for doc in self.documents:
            doc_terms = _doc_terms(doc)
            matched = sorted(set(query_terms) & doc_terms)
            score = round(len(matched) / len(query_terms), 4)
            if len(matched) >= MIN_MATCHED_TERMS and score >= MIN_SCORE:
                scored.append((score, matched, doc))

        scored.sort(key=lambda item: (-item[0], -len(item[1]), item[2].get("title", "")))
        top = scored[:top_k]

        if not top:
            return {
                "query": query,
                "documents": [],
                "total_retrieved": 0,
                "status": "no_relevant_evidence",
                "message": ("No sufficiently relevant evidence found in the local "
                            "knowledge base for this assessment."),
                "scoring_method": SCORING_METHOD,
                "search_terms": query_terms,
            }

        documents = []
        labels = labels or []
        for score, matched, doc in top:
            url = doc.get("url")
            doc_keywords = _doc_terms(doc)
            matched_concepts = sorted(doc_keywords & set(matched))
            # Which of the patient's reported symptoms does this document speak to?
            supported = []
            for label in labels:
                words = {w for w in re.findall(r"[a-z]+", label.lower()) if len(w) > 3}
                if words & set(matched):
                    supported.append(label)
            tier = "strong" if score >= STRONG_SCORE else "partial"
            documents.append({
                "title": doc.get("title", "Untitled"),
                "source": doc.get("source", "Local knowledge base"),
                "published": doc.get("published") or doc.get("version"),
                "url": url if url and url != "#" else None,
                "excerpt": doc.get("summary", "No summary available."),
                "retrieval_score": score,
                "relevance": round(score * 100, 1),
                "relevance_tier": tier,
                "matched_terms": matched,
                "matched_concepts": matched_concepts[:8],
                "supported_symptoms": supported,
                "relevance_explanation": (
                    f"Matched {len(matched)} of {len(query_terms)} search terms: "
                    + ", ".join(matched[:8])
                    + (". This is a strong topical match." if tier == "strong"
                       else ". This is a partial match — treat it as background context, "
                            "not as guidance written for this presentation.")
                ),
                "connection_to_assessment": (
                    "Supports: " + ", ".join(supported) + "."
                    if supported else
                    "Retrieved for search terms derived from your reported symptoms, "
                    "but no single symptom maps cleanly onto this document."
                ),
                "limitations": (
                    "Keyword overlap only — a high score means the wording matches, "
                    "not that this document has been reviewed for your case."
                ),
            })

        return {
            "query": query,
            "documents": documents,
            "total_retrieved": len(documents),
            "status": "retrieval_completed",
            "scoring_method": SCORING_METHOD,
            "search_terms": query_terms,
            "min_score_threshold": MIN_SCORE,
        }


class ContextBuilder:
    """Builds context from retrieved documents for recommendation generation."""

    def build(self, evidence: Dict[str, Any], symptoms: List[str]) -> str:
        docs = evidence.get("documents", [])
        context_parts = ["Retrieved medical evidence:"]
        for doc in docs:
            context_parts.append(f"- {doc['title']}: {doc.get('excerpt', '')}")
        context_parts.append(f"\nPatient symptoms: {', '.join(symptoms)}")
        return "\n".join(context_parts)
