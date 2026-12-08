"""Educational BB84 prepare-and-measure simulator.

Important: this module produces protocol telemetry, not encryption keys. It
does not implement authenticated error correction or privacy amplification and
must never be treated as a physical QKD appliance or production key source.
"""
from __future__ import annotations

import secrets
from dataclasses import dataclass

from app.crypto.qkd_channel import ChannelParameters


@dataclass(frozen=True, slots=True)
class BB84Result:
    rounds_requested: int
    photons_received: int
    sifted_bits: int
    disclosed_test_bits: int
    detected_errors: int
    sample_sufficient: bool
    qber_percent: float | None
    qber_ci95_lower_percent: float | None
    qber_ci95_upper_percent: float | None
    eve_interception_probability: float
    key_generation_permitted: bool = False
    limitation: str = (
        "Telemetry-only simulation: authenticated error correction and privacy "
        "amplification are not implemented; no production key is emitted."
    )


def _wilson_interval(errors: int, samples: int, z: float = 1.959963984540054) -> tuple[float, float]:
    """Return a two-sided Wilson score interval as fractions."""
    if samples <= 0:
        raise ValueError("samples must be positive.")
    p = errors / samples
    z2 = z * z
    denominator = 1.0 + z2 / samples
    center = (p + z2 / (2.0 * samples)) / denominator
    margin = (
        z
        * ((p * (1.0 - p) / samples + z2 / (4.0 * samples * samples)) ** 0.5)
        / denominator
    )
    lower = max(0.0, center - margin)
    upper = min(1.0, center + margin)
    # Avoid tiny positive floating-point residue for the zero-error lower bound.
    if lower < 1e-15:
        lower = 0.0
    return lower, upper


class BB84Simulator:
    """Simulate basis selection, measurement, sifting, sampling and QBER."""

    def __init__(
        self,
        channel: ChannelParameters | None = None,
        *,
        minimum_test_bits: int = 100,
        max_rounds: int = 2_000_000,
    ) -> None:
        if minimum_test_bits < 1:
            raise ValueError("minimum_test_bits must be at least 1.")
        if max_rounds < 256:
            raise ValueError("max_rounds must be at least 256.")
        self.channel = channel or ChannelParameters()
        self.minimum_test_bits = minimum_test_bits
        self.max_rounds = max_rounds

    def run(
        self,
        *,
        rounds: int = 20_000,
        test_fraction: float = 0.20,
    ) -> BB84Result:
        if not 256 <= rounds <= self.max_rounds:
            raise ValueError(f"rounds must be between 256 and {self.max_rounds}.")
        if not 0.05 <= test_fraction <= 0.50:
            raise ValueError("test_fraction must be between 0.05 and 0.50.")

        # 0 = rectilinear (Z), 1 = diagonal (X). secrets is used for all
        # simulation randomness so that deterministic PRNG output is not
        # accidentally mistaken for key-grade randomness.
        # Byte arrays keep memory bounded for larger simulation batches while
        # preserving independent CSPRNG-generated bit and basis choices.
        alice_bits = secrets.token_bytes(rounds)
        alice_bases = secrets.token_bytes(rounds)
        bob_bases = secrets.token_bytes(rounds)

        sifted_alice = bytearray()
        sifted_bob = bytearray()
        received = 0
        for index in range(rounds):
            alice_bit = alice_bits[index] & 1
            alice_basis = alice_bases[index] & 1
            bob_basis = bob_bases[index] & 1
            if secrets.randbelow(1_000_000) < int(
                self.channel.photon_loss_probability * 1_000_000
            ):
                continue
            received += 1

            # Eve's intercept/resend measurement. An incompatible basis gives
            # a random result; Bob then measures the resent state.
            resent_bit = alice_bit
            resent_basis = alice_basis
            if secrets.randbelow(1_000_000) < int(
                self.channel.eve_interception_probability * 1_000_000
            ):
                resent_basis = secrets.randbits(1)
                if resent_basis != alice_basis:
                    resent_bit = secrets.randbits(1)

            if bob_basis == resent_basis:
                bob_bit = resent_bit
            else:
                bob_bit = secrets.randbits(1)

            if secrets.randbelow(1_000_000) < int(
                self.channel.bit_flip_probability * 1_000_000
            ):
                bob_bit ^= 1

            # Basis reconciliation: only matching Alice/Bob bases are retained.
            if alice_basis == bob_basis:
                sifted_alice.append(alice_bit)
                sifted_bob.append(bob_bit)

        if not sifted_alice:
            return BB84Result(
                rounds_requested=rounds,
                photons_received=received,
                sifted_bits=0,
                disclosed_test_bits=0,
                detected_errors=0,
                sample_sufficient=False,
                qber_percent=None,
                qber_ci95_lower_percent=None,
                qber_ci95_upper_percent=None,
                eve_interception_probability=self.channel.eve_interception_probability,
            )

        test_count = min(len(sifted_alice), max(1, int(len(sifted_alice) * test_fraction)))
        # The revealed sample is chosen uniformly without replacement.
        test_indexes = secrets.SystemRandom().sample(range(len(sifted_alice)), test_count)
        errors = sum(sifted_alice[i] != sifted_bob[i] for i in test_indexes)
        qber = errors / test_count
        lower, upper = _wilson_interval(errors, test_count)

        return BB84Result(
            rounds_requested=rounds,
            photons_received=received,
            sifted_bits=len(sifted_alice),
            disclosed_test_bits=test_count,
            detected_errors=errors,
            sample_sufficient=test_count >= self.minimum_test_bits,
            qber_percent=qber * 100.0,
            qber_ci95_lower_percent=lower * 100.0,
            qber_ci95_upper_percent=upper * 100.0,
            eve_interception_probability=self.channel.eve_interception_probability,
        )
