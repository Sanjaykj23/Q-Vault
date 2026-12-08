"""QKD health policy; thresholds are deployment policy, not universal BB84 limits."""
from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class FailoverDecision:
    accept_qkd: bool
    mode: str
    severity: str
    reason: str


class FailoverMonitor:
    def __init__(
        self,
        *,
        qber_threshold_percent: float = 11.0,
        minimum_test_bits: int = 100,
        use_confidence_upper_bound: bool = True,
    ) -> None:
        if not 0 < qber_threshold_percent < 50:
            raise ValueError("qber_threshold_percent must be between 0 and 50.")
        if minimum_test_bits < 1:
            raise ValueError("minimum_test_bits must be positive.")
        self.threshold = qber_threshold_percent
        self.minimum_test_bits = minimum_test_bits
        self.use_confidence_upper_bound = use_confidence_upper_bound

    def evaluate(
        self,
        *,
        link_state: str,
        qber_percent: float | None,
        qber_ci95_upper_percent: float | None,
        disclosed_test_bits: int,
    ) -> FailoverDecision:
        if link_state not in {"UP", "DEGRADED", "DOWN", "UNKNOWN"}:
            raise ValueError("link_state must be UP, DEGRADED, DOWN, or UNKNOWN.")
        if qber_percent is not None and not 0 <= qber_percent <= 100:
            raise ValueError("qber_percent must be between 0 and 100.")
        if qber_ci95_upper_percent is not None and not 0 <= qber_ci95_upper_percent <= 100:
            raise ValueError("QBER confidence bound must be between 0 and 100.")
        if disclosed_test_bits < self.minimum_test_bits:
            return FailoverDecision(False, "PQC_FALLBACK", "HIGH", "Insufficient QBER sample.")
        if link_state != "UP":
            return FailoverDecision(False, "PQC_FALLBACK", "HIGH", f"QKD link state is {link_state}.")
        if qber_percent is None:
            return FailoverDecision(False, "PQC_FALLBACK", "HIGH", "QBER telemetry is unavailable.")
        if self.use_confidence_upper_bound and qber_ci95_upper_percent is None:
            return FailoverDecision(
                False,
                "PQC_FALLBACK",
                "HIGH",
                "QBER confidence interval is unavailable.",
            )
        observed = (
            qber_ci95_upper_percent
            if self.use_confidence_upper_bound
            else qber_percent
        )
        if observed > self.threshold:
            return FailoverDecision(
                False,
                "PQC_FALLBACK",
                "CRITICAL",
                "QBER policy threshold exceeded; reject QKD key material.",
            )
        return FailoverDecision(True, "HYBRID_QKD_PQC", "INFO", "QKD health checks passed.")
