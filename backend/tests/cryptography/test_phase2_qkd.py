from __future__ import annotations

import base64
import hashlib
import json
import threading
import uuid
from datetime import datetime, timedelta, timezone

import httpx
import pytest

from app.core.exceptions import CryptoError
from app.crypto.etsi_kme_client import ETSIQKD014Client, KMEClientError
from app.crypto.failover_monitor import FailoverMonitor
from app.crypto.hybrid_kms import HybridKeyManager, wrap_existing_pqc_session_key
from app.crypto.priority_scheduler import PriorityScheduler, TrafficPriority
from app.crypto.providers.base import ProviderKeyMaterial, ProviderStatus
from app.crypto.providers.qkd_provider import QKDProvider, QKDProviderNotConfiguredError
from app.crypto.qkd_channel import ChannelParameters
from app.crypto.qkd_reservation import (
    InMemoryQKDReservationGate,
    RedisQKDReservationGate,
)
from app.crypto.qkd_simulator import BB84Simulator


def _material(
    provider_type: str,
    key_id: str,
    key_bytes: bytes,
    transcript_hash: str | None = None,
) -> ProviderKeyMaterial:
    now = datetime.now(timezone.utc)
    metadata = {}
    if transcript_hash is not None:
        metadata["transcript_hash"] = transcript_hash
    return ProviderKeyMaterial(
        key_id=key_id,
        algorithm="TEST",
        provider_type=provider_type,
        key_bytes=key_bytes,
        created_at=now,
        expires_at=now + timedelta(minutes=5),
        metadata=metadata,
    )


def test_bb84_no_eve_zero_noise_has_zero_sampled_qber() -> None:
    simulator = BB84Simulator(
        ChannelParameters(
            photon_loss_probability=0.0,
            bit_flip_probability=0.0,
            eve_interception_probability=0.0,
        ),
        minimum_test_bits=100,
    )
    report = simulator.run(rounds=12_000)
    assert report.photons_received == 12_000
    assert report.sifted_bits > 4_000
    assert report.disclosed_test_bits >= 100
    assert report.qber_percent == 0.0
    assert report.qber_ci95_lower_percent == 0.0
    assert report.qber_ci95_upper_percent > 0.0
    assert report.key_generation_permitted is False


def test_bb84_full_intercept_resend_raises_qber_around_quarter() -> None:
    simulator = BB84Simulator(
        ChannelParameters(
            photon_loss_probability=0.0,
            bit_flip_probability=0.0,
            eve_interception_probability=1.0,
        )
    )
    report = simulator.run(rounds=40_000)
    assert report.qber_percent is not None
    assert 18.0 <= report.qber_percent <= 32.0
    assert report.qber_ci95_upper_percent is not None
    assert report.qber_ci95_lower_percent is not None
    assert report.qber_ci95_lower_percent < report.qber_percent < report.qber_ci95_upper_percent


def test_bb84_channel_loss_and_noise_are_reflected_in_telemetry() -> None:
    simulator = BB84Simulator(
        ChannelParameters(
            photon_loss_probability=0.40,
            bit_flip_probability=0.10,
            eve_interception_probability=0.0,
        )
    )
    report = simulator.run(rounds=30_000)
    assert 16_000 < report.photons_received < 20_000
    assert 4.0 <= report.qber_percent <= 17.0


def test_bb84_marks_small_qber_sample_as_insufficient() -> None:
    report = BB84Simulator(minimum_test_bits=100).run(rounds=256, test_fraction=0.05)
    assert report.disclosed_test_bits < 100
    assert report.sample_sufficient is False


def test_bb84_rejects_invalid_configuration() -> None:
    with pytest.raises(ValueError):
        ChannelParameters(photon_loss_probability=1.1)
    with pytest.raises(ValueError):
        BB84Simulator().run(rounds=100)
    with pytest.raises(ValueError):
        BB84Simulator().run(rounds=500, test_fraction=0.9)


def _mock_client(handler) -> ETSIQKD014Client:
    return ETSIQKD014Client(
        "https://kme.test",
        transport=httpx.MockTransport(handler),
        allow_test_transport=True,
    )



def _mock_client_with_expected_id(handler, expected_kme_id: str) -> ETSIQKD014Client:
    return ETSIQKD014Client(
        "https://kme.test",
        expected_kme_id=expected_kme_id,
        transport=httpx.MockTransport(handler),
        allow_test_transport=True,
    )


def test_etsi_client_rejects_unexpected_kme_identity() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200,
            json={"source_KME_ID": "KME-ACTUAL", "stored_key_count": 5},
        )

    with _mock_client_with_expected_id(handler, "KME-EXPECTED") as client:
        with pytest.raises(KMEClientError, match="identity"):
            client.get_status("BANK-B-SAE")


def test_etsi_get_status_and_enc_keys_use_spec_paths_and_payload() -> None:
    key_id = str(uuid.uuid4())
    key = bytes(range(32))
    observed: list[tuple[str, str, bytes, dict | None]] = []

    def handler(request: httpx.Request) -> httpx.Response:
        body = json.loads(request.content.decode()) if request.content else None
        observed.append((request.method, request.url.path, request.url.raw_path, body))
        if request.url.path.endswith("/status"):
            return httpx.Response(200, json={"stored_key_count": 7})
        return httpx.Response(
            200,
            json={"keys": [{"key_ID": key_id, "key": base64.b64encode(key).decode()}]},
        )

    with _mock_client(handler) as client:
        status = client.get_status("BANK B/SAE")
        keys = client.get_keys("BANK B/SAE", number=1, size_bits=256)

    assert status["stored_key_count"] == 7
    assert len(keys) == 1
    assert keys[0].key_id == key_id
    assert keys[0].key_bytes == key
    assert observed[0][0] == "GET"
    assert observed[0][1] == "/api/v1/keys/BANK B/SAE/status"
    assert observed[0][2] == b"/api/v1/keys/BANK%20B%2FSAE/status"
    assert observed[1][0] == "POST"
    assert observed[1][1] == "/api/v1/keys/BANK B/SAE/enc_keys"
    assert observed[1][2] == b"/api/v1/keys/BANK%20B%2FSAE/enc_keys"
    assert observed[1][3] == {"number": 1, "size": 256}


def test_etsi_dec_keys_uses_master_id_in_path_and_object_array() -> None:
    key_id = str(uuid.uuid4())
    secret = b"K" * 32
    seen = {}

    def handler(request: httpx.Request) -> httpx.Response:
        seen["method"] = request.method
        seen["path"] = request.url.path
        seen["body"] = json.loads(request.content.decode())
        return httpx.Response(
            200,
            json={"keys": [{"key_ID": key_id, "key": base64.b64encode(secret).decode()}]},
        )

    with _mock_client(handler) as client:
        keys = client.get_keys_with_ids("MASTER-SAE", [key_id])

    assert seen["method"] == "POST"
    assert seen["path"] == "/api/v1/keys/MASTER-SAE/dec_keys"
    assert seen["body"] == {"key_IDs": [{"key_ID": key_id}]}
    assert keys[0].key_id == key_id
    assert keys[0].key_bytes == secret


def test_etsi_client_rejects_bad_base64_short_keys_and_mismatched_ids() -> None:
    key_id = str(uuid.uuid4())

    def bad_base64(_: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json={"keys": [{"key_ID": key_id, "key": "!!!"}]})

    with _mock_client(bad_base64) as client:
        with pytest.raises(KMEClientError):
            client.get_keys("SLAVE")

    def short_key(_: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200,
            json={"keys": [{"key_ID": key_id, "key": base64.b64encode(b"tiny").decode()}]},
        )

    with _mock_client(short_key) as client:
        with pytest.raises(KMEClientError):
            client.get_keys("SLAVE")

    def wrong_id(_: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200,
            json={"keys": [{"key_ID": str(uuid.uuid4()), "key": base64.b64encode(b"A" * 32).decode()}]},
        )

    with _mock_client(wrong_id) as client:
        with pytest.raises(KMEClientError):
            client.get_keys_with_ids("MASTER", [key_id])


def test_etsi_client_surfaces_server_errors_without_retrying_post() -> None:
    attempts = {"count": 0}

    def handler(_: httpx.Request) -> httpx.Response:
        attempts["count"] += 1
        return httpx.Response(503, json={"message": "unavailable"})

    with _mock_client(handler) as client:
        with pytest.raises(KMEClientError):
            client.get_keys("SLAVE")
    assert attempts["count"] == 1


def test_etsi_requires_https_and_real_mtls_configuration() -> None:
    with pytest.raises(ValueError):
        ETSIQKD014Client("http://not-secure.test")
    with pytest.raises(ValueError):
        ETSIQKD014Client("https://kme.test")


class FakeKMEClient:
    base_url = "https://fake-kme"

    def __init__(self) -> None:
        self.key_id = str(uuid.uuid4())
        self.secret = b"Q" * 32
        self.dec_calls = 0
        self.enc_calls = 0

    def get_status(self, sae_id: str) -> dict:
        return {"stored_key_count": 5}

    def get_keys(self, slave_sae_id: str, **kwargs):
        self.enc_calls += 1
        from app.crypto.etsi_kme_client import KMEKey
        return [KMEKey(self.key_id, self.secret)]

    def get_keys_with_ids(self, master_sae_id: str, key_ids):
        self.dec_calls += 1
        from app.crypto.etsi_kme_client import KMEKey
        return [KMEKey(self.key_id, self.secret)]


def test_qkd_provider_no_arg_constructor_preserves_phase1_compatibility() -> None:
    provider = QKDProvider()
    status = provider.get_status()
    assert status.status_code == "UNCONFIGURED_PHASE_2_PLACEHOLDER"
    assert status.active is False
    with pytest.raises(QKDProviderNotConfiguredError):
        provider.get_key()
    with pytest.raises(QKDProviderNotConfiguredError):
        provider.get_key_by_id(str(uuid.uuid4()))


def test_qkd_provider_master_requests_and_slave_consumes_key_id_once() -> None:
    master_client = FakeKMEClient()
    master = QKDProvider(
        master_client, local_sae_id="A", peer_sae_id="B", role="master"
    )
    material = master.get_key()
    assert material.provider_type == "QKD"
    assert material.key_bytes == b"Q" * 32
    assert material.metadata["expiry_source"] == "local_policy_not_etsi_field"

    slave_client = FakeKMEClient()
    slave_client.key_id = master_client.key_id
    slave_client.secret = master_client.secret
    slave = QKDProvider(
        slave_client, local_sae_id="B", peer_sae_id="A", role="slave"
    )
    received = slave.get_key_by_id(material.key_id)
    assert received.key_bytes == material.key_bytes
    assert slave_client.dec_calls == 1
    with pytest.raises(CryptoError):
        slave.get_key_by_id(material.key_id)


def test_master_provider_rejects_duplicate_key_ids_from_kme() -> None:
    client = FakeKMEClient()
    provider = QKDProvider(client, local_sae_id="A", peer_sae_id="B", role="master")
    first = provider.get_key()
    assert first.key_id == client.key_id
    with pytest.raises(CryptoError, match="already consumed or revoked"):
        provider.get_key()
    assert client.enc_calls == 2


def test_slave_provider_status_does_not_query_master_inventory() -> None:
    observed: list[str] = []

    def handler(request: httpx.Request) -> httpx.Response:
        observed.append(request.url.path)
        return httpx.Response(200, json={"stored_key_count": 9})

    client = _mock_client(handler)
    provider = QKDProvider(
        client,
        local_sae_id="BANK-B-SAE",
        peer_sae_id="BANK-A-SAE",
        role="slave",
    )
    status = provider.get_status()
    assert status.status_code == "SLAVE_INVENTORY_NOT_QUERYABLE"
    assert status.details["active_key_pool_count"] is None
    assert observed == []
    client.close()


def test_qkd_provider_status_does_not_infer_physical_link_up() -> None:
    provider = QKDProvider(
        FakeKMEClient(), local_sae_id="A", peer_sae_id="B", role="master"
    )
    status = provider.get_status()
    assert status.available is True
    assert status.details["active_key_pool_count"] == 5
    assert status.details["link_state"] == "UNKNOWN"


class FakeQKDProvider:
    def __init__(self, *, available: int = 5, fail: bool = False, role: str = "master") -> None:
        self.available = available
        self.role = role
        self.fail = fail
        self.get_calls = 0
        self.by_id_calls = 0
        self.revoked: list[str] = []

    def get_status(self) -> ProviderStatus:
        return ProviderStatus(
            provider_name="fake",
            provider_type="QKD",
            available=self.available > 0,
            active=self.available > 0,
            status_code="ACTIVE" if self.available else "EMPTY",
            details={
                "active_key_pool_count": self.available,
                "key_pool_name": "unit-test-pool",
            },
        )

    def get_key(self, *, purpose="app-encryption") -> ProviderKeyMaterial:
        self.get_calls += 1
        if self.fail:
            raise CryptoError("KME down")
        return _material("QKD", str(uuid.uuid4()), b"Q" * 32)

    def get_key_by_id(self, key_id: str) -> ProviderKeyMaterial:
        self.by_id_calls += 1
        if self.fail:
            raise CryptoError("KME down")
        return _material("QKD", key_id, b"Q" * 32)

    def revoke_key(self, key_id: str) -> None:
        self.revoked.append(key_id)


def _hybrid_manager(qkd, audit_events=None):
    return HybridKeyManager(
        qkd,
        signature_verifier=lambda message, signature, public_key: signature == b"valid",
        audit_hook=(audit_events.append if audit_events is not None else None),
        scheduler=PriorityScheduler(critical_reserve=2),
        failover_monitor=FailoverMonitor(qber_threshold_percent=11.0, minimum_test_bits=100),
    )


def _handshake_inputs():
    transcript = b"canonical authenticated Q-Vault handshake transcript"
    transcript_hash = hashlib.sha256(transcript).hexdigest()
    pqc_material = _material(
        "PQC", "pqc-session-1", b"P" * 32, transcript_hash=transcript_hash
    )
    return transcript, pqc_material


def test_hybrid_critical_combines_qkd_and_pqc_with_hkdf_and_audit() -> None:
    qkd = FakeQKDProvider(available=4)
    events = []
    manager = _hybrid_manager(qkd, events)
    transcript, pqc_material = _handshake_inputs()

    result = manager.establish_session_key(
        pqc_key_material=pqc_material,
        transcript=transcript,
        peer_signature=b"valid",
        trusted_peer_signing_public_key=b"trusted-key",
        priority=TrafficPriority.CRITICAL,
        link_state="UP",
        qber_percent=0.0,
        qber_ci95_upper_percent=1.0,
        disclosed_test_bits=500,
    )

    assert result.mode == "HYBRID_QKD_PQC"
    assert result.key_material.provider_type == "HYBRID"
    assert len(result.key_material.key_bytes) == 32
    assert qkd.get_calls == 1
    assert events[0]["mode"] == "HYBRID_QKD_PQC"
    assert "key_bytes" not in events[0]


def test_hybrid_slave_retrieves_key_by_authenticated_key_id() -> None:
    qkd = FakeQKDProvider(available=4, role="slave")
    manager = _hybrid_manager(qkd)
    transcript, pqc_material = _handshake_inputs()
    key_id = str(uuid.uuid4())

    result = manager.establish_session_key(
        pqc_key_material=pqc_material,
        transcript=transcript,
        peer_signature=b"valid",
        trusted_peer_signing_public_key=b"trusted-key",
        priority=TrafficPriority.CRITICAL,
        link_state="UP",
        qber_percent=0.0,
        qber_ci95_upper_percent=1.0,
        disclosed_test_bits=500,
        qkd_key_id=key_id,
    )
    assert result.mode == "HYBRID_QKD_PQC"
    assert qkd.by_id_calls == 1
    assert qkd.get_calls == 0


def test_routine_traffic_never_consumes_qkd() -> None:
    qkd = FakeQKDProvider(available=20)
    manager = _hybrid_manager(qkd)
    transcript, pqc_material = _handshake_inputs()
    result = manager.establish_session_key(
        pqc_key_material=pqc_material,
        transcript=transcript,
        peer_signature=b"valid",
        trusted_peer_signing_public_key=b"trusted-key",
        priority=TrafficPriority.ROUTINE,
        link_state="UP",
        qber_percent=0.0,
        qber_ci95_upper_percent=1.0,
        disclosed_test_bits=500,
    )
    assert result.mode == "PQC_ONLY"
    assert result.key_material.provider_type == "PQC"
    assert qkd.get_calls == 0


def test_high_priority_respects_critical_qkd_reserve() -> None:
    qkd = FakeQKDProvider(available=2)
    manager = _hybrid_manager(qkd)
    transcript, pqc_material = _handshake_inputs()
    result = manager.establish_session_key(
        pqc_key_material=pqc_material,
        transcript=transcript,
        peer_signature=b"valid",
        trusted_peer_signing_public_key=b"trusted-key",
        priority=TrafficPriority.HIGH,
        link_state="UP",
        qber_percent=0.0,
        qber_ci95_upper_percent=1.0,
        disclosed_test_bits=500,
    )
    assert result.mode == "PQC_ONLY"
    assert qkd.get_calls == 0


@pytest.mark.parametrize(
    ("link_state", "qber", "upper", "sample_bits"),
    [
        ("DOWN", 0.0, 1.0, 500),
        ("DEGRADED", 0.0, 1.0, 500),
        ("UP", 20.0, 25.0, 500),
        ("UP", 0.0, None, 500),
        ("UP", 0.0, 1.0, 10),
        ("UP", None, None, 500),
        ("UNKNOWN", 0.0, 1.0, 500),
    ],
)
def test_unhealthy_qkd_fails_over_to_pqc(
    link_state, qber, upper, sample_bits
) -> None:
    qkd = FakeQKDProvider(available=10)
    manager = _hybrid_manager(qkd)
    transcript, pqc_material = _handshake_inputs()
    result = manager.establish_session_key(
        pqc_key_material=pqc_material,
        transcript=transcript,
        peer_signature=b"valid",
        trusted_peer_signing_public_key=b"trusted-key",
        priority=TrafficPriority.CRITICAL,
        link_state=link_state,
        qber_percent=qber,
        qber_ci95_upper_percent=upper,
        disclosed_test_bits=sample_bits,
    )
    assert result.mode == "PQC_FALLBACK"
    assert result.key_material.provider_type == "PQC"
    assert qkd.get_calls == 0


def test_kme_key_acquisition_error_falls_back_without_legacy_crypto() -> None:
    qkd = FakeQKDProvider(available=5, fail=True)
    manager = _hybrid_manager(qkd)
    transcript, pqc_material = _handshake_inputs()
    result = manager.establish_session_key(
        pqc_key_material=pqc_material,
        transcript=transcript,
        peer_signature=b"valid",
        trusted_peer_signing_public_key=b"trusted-key",
        priority=TrafficPriority.CRITICAL,
        link_state="UP",
        qber_percent=0.0,
        qber_ci95_upper_percent=1.0,
        disclosed_test_bits=500,
    )
    assert result.mode == "PQC_FALLBACK"
    assert result.key_material.provider_type == "PQC"


def test_invalid_signature_or_transcript_binding_fails_closed() -> None:
    qkd = FakeQKDProvider(available=5)
    manager = _hybrid_manager(qkd)
    transcript, pqc_material = _handshake_inputs()

    with pytest.raises(CryptoError):
        manager.establish_session_key(
            pqc_key_material=pqc_material,
            transcript=transcript,
            peer_signature=b"invalid",
            trusted_peer_signing_public_key=b"trusted-key",
            priority=TrafficPriority.CRITICAL,
            link_state="UP",
            qber_percent=0.0,
            qber_ci95_upper_percent=1.0,
            disclosed_test_bits=500,
        )

    mismatched = _material("PQC", "pqc-session-2", b"P" * 32, "0" * 64)
    with pytest.raises(CryptoError):
        manager.establish_session_key(
            pqc_key_material=mismatched,
            transcript=transcript,
            peer_signature=b"valid",
            trusted_peer_signing_public_key=b"trusted-key",
            priority=TrafficPriority.CRITICAL,
            link_state="UP",
            qber_percent=0.0,
            qber_ci95_upper_percent=1.0,
            disclosed_test_bits=500,
        )
    assert qkd.get_calls == 0


def test_audit_hook_failure_prevents_key_release() -> None:
    qkd = FakeQKDProvider(available=5)

    def broken_audit(_event):
        raise RuntimeError("audit storage unavailable")

    manager = HybridKeyManager(
        qkd,
        signature_verifier=lambda *_: True,
        audit_hook=broken_audit,
    )
    transcript, pqc_material = _handshake_inputs()
    with pytest.raises(CryptoError):
        manager.establish_session_key(
            pqc_key_material=pqc_material,
            transcript=transcript,
            peer_signature=b"valid",
            trusted_peer_signing_public_key=b"trusted-key",
            priority=TrafficPriority.ROUTINE,
            link_state="UP",
            qber_percent=0.0,
            qber_ci95_upper_percent=1.0,
            disclosed_test_bits=500,
        )


def test_redis_reservation_gate_uses_atomic_lease_and_compare_delete() -> None:
    class FakeRedis:
        def __init__(self) -> None:
            self.values: dict[str, str] = {}
            self.lock = threading.Lock()

        def set(self, key, value, *, nx=False, px=None):
            with self.lock:
                if nx and key in self.values:
                    return None
                self.values[key] = value
                return True

        def eval(self, script, numkeys, key, token):
            with self.lock:
                if self.values.get(key) == token:
                    del self.values[key]
                    return 1
                return 0

    client = FakeRedis()
    gate = RedisQKDReservationGate(client)
    with gate.reserve(pool_id="BANK-A:BANK-B") as first:
        assert first is True
        with gate.reserve(pool_id="BANK-A:BANK-B") as second:
            assert second is False
    assert client.values == {}


def test_reservation_gate_prevents_two_workers_spending_same_last_key() -> None:
    gate = InMemoryQKDReservationGate()
    entered = threading.Event()
    release = threading.Event()
    outcomes: list[bool] = []

    def first_worker():
        with gate.reserve(pool_id="pool-A") as ok:
            outcomes.append(ok)
            entered.set()
            release.wait(timeout=2)

    thread = threading.Thread(target=first_worker)
    thread.start()
    assert entered.wait(timeout=2)
    with gate.reserve(pool_id="pool-A") as second:
        outcomes.append(second)
    release.set()
    thread.join(timeout=2)
    assert outcomes.count(True) == 1
    assert outcomes.count(False) == 1



def test_wrap_existing_handshake_key_binds_exact_transcript() -> None:
    transcript = b"canonical transcript"
    now = datetime.now(timezone.utc)
    material = wrap_existing_pqc_session_key(
        key_id="session-123",
        key_bytes=b"P" * 32,
        transcript=transcript,
        created_at=now,
        expires_at=now + timedelta(minutes=5),
    )
    assert material.provider_type == "PQC"
    assert material.metadata["transcript_hash"] == hashlib.sha256(transcript).hexdigest()
    with pytest.raises(CryptoError):
        wrap_existing_pqc_session_key(
            key_id="session-123",
            key_bytes=b"short",
            transcript=transcript,
            created_at=now,
            expires_at=now + timedelta(minutes=5),
        )


def test_master_and_slave_derive_identical_hybrid_session_key() -> None:
    transcript, pqc_material = _handshake_inputs()
    shared_key_id = str(uuid.uuid4())
    master_qkd = FakeQKDProvider(available=4, role="master")
    slave_qkd = FakeQKDProvider(available=4, role="slave")
    master = _hybrid_manager(master_qkd)
    slave = _hybrid_manager(slave_qkd)

    common = dict(
        pqc_key_material=pqc_material,
        transcript=transcript,
        peer_signature=b"valid",
        trusted_peer_signing_public_key=b"trusted-key",
        priority=TrafficPriority.CRITICAL,
        link_state="UP",
        qber_percent=0.0,
        qber_ci95_upper_percent=1.0,
        disclosed_test_bits=500,
    )
    master_result = master.establish_session_key(**common)
    slave_result = slave.establish_session_key(**common, qkd_key_id=shared_key_id)

    assert master_result.mode == slave_result.mode == "HYBRID_QKD_PQC"
    assert master_result.key_material.key_bytes == slave_result.key_material.key_bytes



class InMemoryETSI014PairNetwork:
    """Test-only paired KME fixture; never used as a real QKD key source."""

    def __init__(self) -> None:
        self.records: dict[tuple[str, str, str], dict] = {}

    def preload(self, master_sae: str, slave_sae: str, key_bytes: bytes) -> str:
        key_id = str(uuid.uuid4())
        self.records[(master_sae, slave_sae, key_id)] = {
            "key": key_bytes,
            "master_delivered": False,
            "slave_delivered": False,
        }
        return key_id

    def transport(self, local_sae: str) -> httpx.MockTransport:
        def handler(request: httpx.Request) -> httpx.Response:
            parts = request.url.path.split("/")
            if request.method == "GET" and parts[-1] == "status":
                target_sae = parts[-2]
                if target_sae == local_sae:
                    count = sum(
                        1 for (master, slave, _), row in self.records.items()
                        if slave == local_sae and not row["slave_delivered"]
                    )
                else:
                    count = sum(
                        1 for (master, slave, _), row in self.records.items()
                        if master == local_sae and slave == target_sae and not row["master_delivered"]
                    )
                return httpx.Response(200, json={"stored_key_count": count})

            if request.method == "POST" and parts[-1] == "enc_keys":
                slave_sae = parts[-2]
                for (master, slave, key_id), row in self.records.items():
                    if master == local_sae and slave == slave_sae and not row["master_delivered"]:
                        row["master_delivered"] = True
                        return httpx.Response(
                            200,
                            json={"keys": [{
                                "key_ID": key_id,
                                "key": base64.b64encode(row["key"]).decode("ascii"),
                            }]},
                        )
                return httpx.Response(503, json={"message": "no keys"})

            if request.method == "POST" and parts[-1] == "dec_keys":
                master_sae = parts[-2]
                body = json.loads(request.content.decode())
                wanted = {item["key_ID"] for item in body["key_IDs"]}
                returned = []
                for (master, slave, key_id), row in self.records.items():
                    if (
                        master == master_sae
                        and slave == local_sae
                        and key_id in wanted
                        and row["master_delivered"]
                        and not row["slave_delivered"]
                    ):
                        row["slave_delivered"] = True
                        returned.append({
                            "key_ID": key_id,
                            "key": base64.b64encode(row["key"]).decode("ascii"),
                        })
                return httpx.Response(200, json={"keys": returned})

            return httpx.Response(404, json={"message": "not found"})

        return httpx.MockTransport(handler)


def test_two_bank_etsi_kme_to_hybrid_kms_end_to_end() -> None:
    """Master and slave fetch the same ETSI key and derive the same session key."""
    network = InMemoryETSI014PairNetwork()
    key_id = network.preload("BANK-A-SAE", "BANK-B-SAE", b"Q" * 32)

    client_a = ETSIQKD014Client(
        "https://kme-a.test",
        transport=network.transport("BANK-A-SAE"),
        allow_test_transport=True,
    )
    client_b = ETSIQKD014Client(
        "https://kme-b.test",
        transport=network.transport("BANK-B-SAE"),
        allow_test_transport=True,
    )
    provider_a = QKDProvider(
        client_a, local_sae_id="BANK-A-SAE", peer_sae_id="BANK-B-SAE", role="master"
    )
    provider_b = QKDProvider(
        client_b, local_sae_id="BANK-B-SAE", peer_sae_id="BANK-A-SAE", role="slave"
    )

    transcript, pqc_material = _handshake_inputs()
    # The report supplies simulated QBER telemetry only; it does not supply the
    # QKD key. The paired test KME fixture supplies the shared test key.
    qber_report = BB84Simulator(
        ChannelParameters(
            photon_loss_probability=0.0,
            bit_flip_probability=0.0,
            eve_interception_probability=0.0,
        )
    ).run(rounds=20_000)

    kwargs = dict(
        pqc_key_material=pqc_material,
        transcript=transcript,
        peer_signature=b"valid",
        trusted_peer_signing_public_key=b"trusted-key",
        priority=TrafficPriority.CRITICAL,
        link_state="UP",
        qber_percent=qber_report.qber_percent,
        qber_ci95_upper_percent=qber_report.qber_ci95_upper_percent,
        disclosed_test_bits=qber_report.disclosed_test_bits,
    )
    result_a = _hybrid_manager(provider_a).establish_session_key(**kwargs)
    delivered_key_id = result_a.key_material.metadata["qkd_key_id"]
    assert delivered_key_id == key_id

    result_b = _hybrid_manager(provider_b).establish_session_key(
        **kwargs,
        qkd_key_id=delivered_key_id,
    )
    assert result_a.mode == result_b.mode == "HYBRID_QKD_PQC"
    assert result_a.key_material.key_bytes == result_b.key_material.key_bytes
    assert network.records[("BANK-A-SAE", "BANK-B-SAE", key_id)]["master_delivered"]
    assert network.records[("BANK-A-SAE", "BANK-B-SAE", key_id)]["slave_delivered"]
    client_a.close()
    client_b.close()
