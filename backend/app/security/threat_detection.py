"""Threat classification and anomaly detection helpers."""

from __future__ import annotations


def classify_threat_severity(event_type: str) -> str:
    high_events = {
        "REPLAY_ATTACK_SIMULATION",
        "CIPHERTEXT_TAMPERING_SIMULATION",
        "MITM_KEY_SUBSTITUTION_SIMULATION",
        "REFRESH_TOKEN_REUSE",
        "SIGNATURE_VERIFICATION_FAILED",
        "HANDSHAKE_TRANSCRIPT_MISMATCH",
    }
    medium_events = {
        "FAILED_AUTHENTICATION",
        "RATE_LIMIT_TRIGGERED",
        "CSRF_FAILURE",
    }
    if event_type in high_events:
        return "HIGH"
    if event_type in medium_events:
        return "MEDIUM"
    return "INFO"
