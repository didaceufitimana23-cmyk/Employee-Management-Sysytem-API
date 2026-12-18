"""Central, tunable business constants (credit scoring, risk levels)."""

from app.models.base import RiskLevel

CREDIT_INITIAL_SCORE = 500
CREDIT_ON_TIME_INSTALLMENT_PAID = 10
CREDIT_LOAN_COMPLETED_NO_OVERDUE = 30
CREDIT_INSTALLMENT_OVERDUE = -20
CREDIT_LOAN_DEFAULTED = -100
CREDIT_LATE_PAYMENT_APPROVED = -5

RISK_THRESHOLDS: tuple[tuple[int, RiskLevel], ...] = (
    (800, RiskLevel.VERY_LOW),
    (650, RiskLevel.LOW),
    (500, RiskLevel.MEDIUM),
    (350, RiskLevel.HIGH),
    (0, RiskLevel.VERY_HIGH),
)

# Severity ordering: 0 = best (VERY_LOW) ... 4 = worst (VERY_HIGH).
RISK_ORDER: dict[str, int] = {
    "VERY_LOW": 0,
    "LOW": 1,
    "MEDIUM": 2,
    "HIGH": 3,
    "VERY_HIGH": 4,
}


def risk_level_for_score(score: int) -> RiskLevel:
    """Map a 0-1000 credit score to its risk level (higher score = lower risk)."""
    level = RiskLevel.VERY_HIGH
    for threshold, mapped in sorted(RISK_THRESHOLDS, key=lambda t: t[0]):
        if score >= threshold:
            level = mapped
            break
    return level


def risk_is_at_least(level: str | RiskLevel, threshold: str | RiskLevel) -> bool:
    """Return True when ``level`` is at least as risky as ``threshold``."""

    def _key(value: str | RiskLevel) -> str:
        return str(value.value if hasattr(value, "value") else value)

    return RISK_ORDER.get(_key(level), RISK_ORDER["VERY_HIGH"]) >= RISK_ORDER.get(
        _key(threshold), RISK_ORDER["VERY_HIGH"]
    )
