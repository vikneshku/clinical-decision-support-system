from typing import Dict, Any, List
from ..patterns.rag import MedicalKnowledgeRetriever


class EvidenceService:
    """Orchestrates medical evidence retrieval using RAG."""

    @staticmethod
    def retrieve(query: str, symptoms: List[str] = None,
                 labels: List[str] = None) -> Dict[str, Any]:
        retriever = MedicalKnowledgeRetriever()
        return retriever.retrieve(query, symptoms, labels)
