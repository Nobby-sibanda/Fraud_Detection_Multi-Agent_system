import random
from google.adk.agents import Agent

MODEL = "gemini-2.5-pro"


def check_transaction_velocity(account_id: str, time_window_hours: int) -> dict:
    """Checks how many transactions an account made in a given time window."""
    count = random.randint(1, 15)
    return {
        "account_id": account_id,
        "time_window_hours": time_window_hours,
        "transaction_count": count,
        "average_amount": round(random.uniform(20, 500), 2),
        "unusual": count > 8,
    }


def verify_merchant(merchant_id: str) -> dict:
    """Verifies merchant reputation and known fraud association."""
    risk_scores = {"MERCH_001": 0.1, "MERCH_002": 0.85, "MERCH_003": 0.4}
    score = risk_scores.get(merchant_id, round(random.uniform(0.0, 1.0), 2))
    return {
        "merchant_id": merchant_id,
        "fraud_risk_score": score,
        "is_flagged": score > 0.7,
        "category": random.choice(["retail", "online", "travel", "gambling", "crypto"]),
        "country": random.choice(["US", "UK", "NG", "RU", "CN", "DE"]),
    }


def analyze_geolocation(transaction_country: str, account_home_country: str) -> dict:
    """Checks whether the transaction location is consistent with account history."""
    mismatch = transaction_country != account_home_country
    high_risk_countries = ["RU", "NG", "KP", "IR"]
    return {
        "transaction_country": transaction_country,
        "account_home_country": account_home_country,
        "location_mismatch": mismatch,
        "high_risk_country": transaction_country in high_risk_countries,
        "risk_flag": mismatch or transaction_country in high_risk_countries,
    }


def check_card_usage_pattern(card_last4: str, transaction_amount: float) -> dict:
    """Analyzes card usage patterns against historical spend profile."""
    avg_spend = round(random.uniform(50, 300), 2)
    deviation = abs(transaction_amount - avg_spend) / max(avg_spend, 1)
    return {
        "card_last4": card_last4,
        "transaction_amount": transaction_amount,
        "historical_avg_spend": avg_spend,
        "deviation_ratio": round(deviation, 2),
        "amount_anomaly": deviation > 3.0,
        "card_present": random.choice([True, False]),
        "new_merchant": random.choice([True, False]),
    }


transaction_analyzer = Agent(
    name="transaction_analyzer",
    model=MODEL,
    description="Analyzes a financial transaction for fraud indicators using multiple detection tools.",
    instruction="""You are an expert fraud analyst. When given a transaction, use ALL available tools
to gather comprehensive fraud signals:
1. check_transaction_velocity - check recent transaction frequency for the account
2. verify_merchant - assess the merchant's fraud risk score
3. analyze_geolocation - compare transaction location vs account home country
4. check_card_usage_pattern - compare amount against historical spend

Synthesize findings from all tools into a clear summary covering:
- Velocity signals (unusual frequency?)
- Merchant risk (flagged or high-risk?)
- Geographic risk (location mismatch or high-risk country?)
- Spend pattern (amount anomaly or new merchant?)

Be thorough and specific — the risk scorer depends on your completeness.""",
    tools=[
        check_transaction_velocity,
        verify_merchant,
        analyze_geolocation,
        check_card_usage_pattern,
    ],
)

root_agent = transaction_analyzer
