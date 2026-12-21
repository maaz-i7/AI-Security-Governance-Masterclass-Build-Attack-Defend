"""Risk scoring helpers for the AI Security Gateway lab."""

from __future__ import annotations

from models import RiskLevel, SecurityFinding


SEVERITY_BASE_SCORES: dict[RiskLevel, int] = {
    RiskLevel.LOW: 10,
    RiskLevel.MEDIUM: 35,
    RiskLevel.HIGH: 65,
    RiskLevel.CRITICAL: 95,
}


def clamp_score(score: int) -> int:
    """Keep scores inside the 0-100 range."""

    return max(0, min(100, int(score)))


def score_findings(findings: list[SecurityFinding]) -> int:
    """Calculate one combined risk score from all findings.

    The first finding contributes its full score. Additional findings add a
    smaller amount so multiple medium findings can still push a request into a
    review state without instantly making every request critical.
    """

    if not findings:
        return 0

    sorted_scores = sorted((finding.score for finding in findings), reverse=True)
    total = sorted_scores[0]

    for extra_score in sorted_scores[1:]:
        total += int(extra_score * 0.35)

    return clamp_score(total)


def risk_level_from_score(score: int) -> RiskLevel:
    """Map a numeric risk score to a simple risk level."""

    score = clamp_score(score)

    if score >= 85:
        return RiskLevel.CRITICAL
    if score >= 60:
        return RiskLevel.HIGH
    if score >= 30:
        return RiskLevel.MEDIUM
    return RiskLevel.LOW
