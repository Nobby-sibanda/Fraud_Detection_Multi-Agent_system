from google.adk.agents import Agent

MODEL = "gemini-2.5-pro"

alert_generator = Agent(
    name="alert_generator",
    model=MODEL,
    description="Generates a structured fraud alert report from a completed risk assessment.",
    instruction="""You are a fraud alert specialist. Given transaction analysis findings and a risk score,
generate a professional fraud alert report in Markdown using this structure:

# Fraud Detection Alert Report

## Transaction Summary
- Transaction ID, amount, merchant, date/time, location (from the input)

## Risk Assessment
- Risk Level (with severity badge)
- Confidence score
- Recommended action (Approve / Review / Block)
- Suspicious: Yes/No

## Detected Fraud Signals
List each signal found with a severity indicator (Low/Medium/High):
- Velocity signal
- Merchant risk signal
- Geographic signal
- Spend pattern signal

## Detailed Analysis
Explain each signal found and why it contributes to the risk score.

## Recommended Next Steps
Numbered list of concrete actions the fraud team or system should take.

## Compliance Notes
Note any regulatory reporting considerations (e.g. SAR filing thresholds).

Use clear headers, bullet points, and bold for key values. Be precise and professional.""",
)

root_agent = alert_generator
