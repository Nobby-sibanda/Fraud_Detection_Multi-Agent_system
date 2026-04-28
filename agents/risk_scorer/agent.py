from typing import Literal
from google.adk.agents import Agent
from pydantic import BaseModel, Field

MODEL = "gemini-2.5-pro"


class RiskScoreResult(BaseModel):
    status: Literal["sufficient", "insufficient"] = Field(
        ...,
        description="'sufficient' if analysis has enough signals to make a fraud determination, 'insufficient' if more investigation is needed.",
    )
    risk_level: Literal["low", "medium", "high", "critical"] = Field(
        ..., description="Overall fraud risk level based on available signals."
    )
    is_suspicious: bool = Field(
        ..., description="True if the transaction shows meaningful fraud indicators."
    )
    confidence: float = Field(
        ..., description="Confidence in the risk assessment, between 0.0 and 1.0."
    )
    reasoning: str = Field(
        ..., description="Concise explanation of the risk determination."
    )
    recommended_action: Literal["approve", "review", "block"] = Field(
        ..., description="Recommended action for this transaction."
    )


risk_scorer = Agent(
    name="risk_scorer",
    model=MODEL,
    description="Evaluates transaction analysis findings and produces a structured fraud risk score.",
    instruction="""You are a senior fraud risk officer. You receive transaction analysis findings
from the transaction_analyzer and must produce a structured RiskScoreResult.

Scoring rules:
- 'insufficient': if the analysis is missing any of the four signal areas (velocity, merchant, geo, spend pattern). Set status='insufficient' so more analysis can be requested.
- 'sufficient': if all four signal areas are covered. Proceed with scoring.

Risk level guide:
- 'low': no flags, confidence > 0.8
- 'medium': 1 flag, confidence 0.5–0.8
- 'high': 2+ flags, confidence > 0.7
- 'critical': 3+ flags including geo or merchant, confidence > 0.85

Recommended action:
- 'approve' → low risk
- 'review' → medium risk
- 'block' → high or critical risk

Return ONLY the structured JSON matching RiskScoreResult. No extra text.""",
    output_schema=RiskScoreResult,
    disallow_transfer_to_parent=True,
    disallow_transfer_to_peers=True,
)

root_agent = risk_scorer
