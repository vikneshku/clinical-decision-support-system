from typing import Dict, Any, Callable
import logging

logger = logging.getLogger(__name__)


class Tool:
    """Base class for tools in the Tool Use pattern."""

    def __init__(self, name: str, description: str, func: Callable):
        self.name = name
        self.description = description
        self.func = func

    def execute(self, **kwargs) -> Dict[str, Any]:
        logger.info(f"Executing tool: {self.name}")
        try:
            result = self.func(**kwargs)
            return {"status": "success", "tool": self.name, "result": result}
        except Exception as e:
            return {"status": "error", "tool": self.name, "error": str(e)}


class ToolRegistry:
    """Registry that holds available tools and routes requests."""

    def __init__(self):
        self._tools: Dict[str, Tool] = {}

    def register(self, tool: Tool) -> None:
        self._tools[tool.name] = tool
        logger.info(f"Registered tool: {tool.name}")

    def get_tool(self, name: str) -> Tool:
        return self._tools.get(name)

    def list_tools(self):
        return [{"name": t.name, "description": t.description} for t in self._tools.values()]

    def invoke(self, tool_name: str, **kwargs) -> Dict[str, Any]:
        tool = self._tools.get(tool_name)
        if not tool:
            return {"status": "error", "error": f"Tool '{tool_name}' not found"}
        return tool.execute(**kwargs)


def create_default_registry() -> ToolRegistry:
    """Create registry with all clinical tools."""
    from ..services.symptom_extractor import extract_clinical_info
    from ..services.risk_assessor import RiskAssessor
    from ..services.safety_validator import SafetyValidator
    from ..services.prediction_service import PredictionService
    from ..services.evidence_service import EvidenceService
    from ..services.recommendation_service import RecommendationService

    registry = ToolRegistry()

    registry.register(Tool(
        name="SymptomExtractionTool",
        description="Extract structured symptoms from natural language input",
        func=lambda **kw: extract_clinical_info(kw.get("text", "")),
    ))

    registry.register(Tool(
        name="RiskAssessmentTool",
        description="Assess clinical risk level from symptoms and patient context",
        func=lambda **kw: RiskAssessor.assess(kw.get("symptoms", []), kw.get("context", {})),
    ))

    registry.register(Tool(
        name="DiseasePredictionTool",
        description="Predict possible conditions from symptoms",
        func=lambda **kw: PredictionService.predict(kw.get("symptoms", []), kw.get("context", {})),
    ))

    registry.register(Tool(
        name="MedicalKnowledgeRetrievalTool",
        description="Retrieve relevant medical evidence for symptoms",
        func=lambda **kw: EvidenceService.retrieve(kw.get("query", ""), kw.get("symptoms", [])),
    ))

    registry.register(Tool(
        name="SafetyValidationTool",
        description="Validate safety of prediction and recommendation",
        func=lambda **kw: SafetyValidator.validate(kw.get("assessment_data", {})),
    ))

    registry.register(Tool(
        name="RecommendationTool",
        description="Generate clinical recommendations",
        func=lambda **kw: RecommendationService.generate(kw.get("assessment_data", {})),
    ))

    return registry
