"""Configurable BB84 channel effects for the Q-Vault Phase 2 simulator.

This is a discrete educational model. It does not model optical power,
polarization drift, detector behavior, decoy states, or device side channels.
"""
from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class ChannelParameters:
    """Probabilities are fractions in [0, 1]."""

    photon_loss_probability: float = 0.02
    bit_flip_probability: float = 0.0
    eve_interception_probability: float = 0.0

    def __post_init__(self) -> None:
        for name, value in (
            ("photon_loss_probability", self.photon_loss_probability),
            ("bit_flip_probability", self.bit_flip_probability),
            ("eve_interception_probability", self.eve_interception_probability),
        ):
            if not 0.0 <= value <= 1.0:
                raise ValueError(f"{name} must be between 0 and 1.")
