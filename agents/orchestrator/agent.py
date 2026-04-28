import os
import json
from typing import AsyncGenerator
from google.adk.agents import BaseAgent, LoopAgent, SequentialAgent
from google.adk.agents.remote_a2a_agent import RemoteA2aAgent
from google.adk.events import Event, EventActions
from google.adk.agents.invocation_context import InvocationContext
from google.adk.agents.callback_context import CallbackContext

from authenticated_httpx import create_authenticated_client


def create_save_output_callback(key: str):
    """Creates a callback that persists an agent's last text output to session state."""
    def callback(callback_context: CallbackContext, **kwargs) -> None:
        ctx = callback_context
        for event in reversed(ctx.session.events):
            if event.author == ctx.agent_name and event.content and event.content.parts:
                text = event.content.parts[0].text
                if text:
                    if key == "risk_score" and text.strip().startswith("{"):
                        try:
                            ctx.state[key] = json.loads(text)
                        except json.JSONDecodeError:
                            ctx.state[key] = text
                    else:
                        ctx.state[key] = text
                    print(f"[{ctx.agent_name}] Saved output to state['{key}']")
                    return
    return callback


# --- Remote Sub-Agents ---

analyzer_url = os.environ.get(
    "TRANSACTION_ANALYZER_AGENT_CARD_URL",
    "http://localhost:8001/a2a/agent/.well-known/agent-card.json",
)
transaction_analyzer = RemoteA2aAgent(
    name="transaction_analyzer",
    agent_card=analyzer_url,
    description="Analyzes a transaction for fraud signals using velocity, merchant, geo, and spend tools.",
    after_agent_callback=create_save_output_callback("analysis_findings"),
    httpx_client=create_authenticated_client(analyzer_url),
)

scorer_url = os.environ.get(
    "RISK_SCORER_AGENT_CARD_URL",
    "http://localhost:8002/a2a/agent/.well-known/agent-card.json",
)
risk_scorer = RemoteA2aAgent(
    name="risk_scorer",
    agent_card=scorer_url,
    description="Scores fraud risk from transaction analysis findings.",
    after_agent_callback=create_save_output_callback("risk_score"),
    httpx_client=create_authenticated_client(scorer_url),
)

alert_url = os.environ.get(
    "ALERT_GENERATOR_AGENT_CARD_URL",
    "http://localhost:8003/a2a/agent/.well-known/agent-card.json",
)
alert_generator = RemoteA2aAgent(
    name="alert_generator",
    agent_card=alert_url,
    description="Generates a fraud alert report from the completed risk assessment.",
    httpx_client=create_authenticated_client(alert_url),
)


# --- Escalation Checker ---

class EscalationChecker(BaseAgent):
    """Breaks the analysis loop when the risk_scorer has enough signal (status='sufficient')."""

    async def _run_async_impl(self, ctx: InvocationContext) -> AsyncGenerator[Event, None]:
        risk_score = ctx.session.state.get("risk_score")
        is_sufficient = (
            isinstance(risk_score, dict) and risk_score.get("status") == "sufficient"
        )
        if is_sufficient:
            yield Event(author=self.name, actions=EventActions(escalate=True))
        else:
            yield Event(author=self.name)


escalation_checker = EscalationChecker(name="escalation_checker")


# --- Orchestration Pipeline ---

analysis_loop = LoopAgent(
    name="analysis_loop",
    description="Iteratively analyzes the transaction and scores risk until sufficient signal is gathered.",
    sub_agents=[transaction_analyzer, risk_scorer, escalation_checker],
    max_iterations=3,
)

root_agent = SequentialAgent(
    name="fraud_detection_pipeline",
    description="Analyzes a transaction for fraud and generates an alert report.",
    sub_agents=[analysis_loop, alert_generator],
)
