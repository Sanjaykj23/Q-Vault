import React, { useState } from 'react';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { FileLock2, Radio, Repeat, ShieldAlert, ShieldX } from 'lucide-react';
import { apiClient } from '../../services/api';
import type { SimulatedPacket, SimulationOutcome } from '../../types';
import {
  AlertBanner,
  Badge,
  Button,
  Card,
  CardHeader,
  EmptyState,
  Spinner,
} from '../../components/ui/primitives';
import { extractApiErrorMessage, formatDateTime } from '../../utils/format';

export const AttackSimulatorPage: React.FC = () => {
  const queryClient = useQueryClient();
  const [selectedCaptureId, setSelectedCaptureId] = useState<string>('');
  const [profile, setProfile] = useState<'PQC_ML_KEM_768' | 'LEGACY_RSA_2048_COMPARISON'>(
    'PQC_ML_KEM_768',
  );
  const [lastOutcome, setLastOutcome] = useState<SimulationOutcome | null>(null);
  const [errMsg, setErrMsg] = useState<string | null>(null);

  const packetsQuery = useQuery({
    queryKey: ['simulated-packets'],
    queryFn: async () => (await apiClient.get<SimulatedPacket[]>('/security/packets')).data,
  });

  const activeCaptureId = selectedCaptureId || packetsQuery.data?.[0]?.capture_id || '';
  const activePacket = packetsQuery.data?.find((p) => p.capture_id === activeCaptureId);

  const interceptMutation = useMutation({
    mutationFn: async () =>
      (
        await apiClient.post<SimulatedPacket>('/security/simulate/interception', {
          sender_label: 'SYNTHETIC_CUSTOMER_ALICE',
          receiver_label: 'QVAULT_SETTLEMENT_GATEWAY',
          synthetic_amount_paise: 250_000,
          sensitivity_classification: 'SYNTHETIC_FINANCIAL_HIGH',
          algorithm_profile: profile,
        })
      ).data,
    onSuccess: (pkt) => {
      setErrMsg(null);
      setSelectedCaptureId(pkt.capture_id);
      void queryClient.invalidateQueries({ queryKey: ['simulated-packets'] });
      void queryClient.invalidateQueries({ queryKey: ['security-summary'] });
      void queryClient.invalidateQueries({ queryKey: ['security-events'] });
    },
    onError: (e) => setErrMsg(extractApiErrorMessage(e)),
  });

  const replayMutation = useMutation({
    mutationFn: async () =>
      (
        await apiClient.post<SimulationOutcome>('/security/simulate/replay', {
          capture_id: activeCaptureId,
        })
      ).data,
    onSuccess: (out) => {
      setErrMsg(null);
      setLastOutcome(out);
      void queryClient.invalidateQueries({ queryKey: ['simulated-packets'] });
      void queryClient.invalidateQueries({ queryKey: ['security-summary'] });
      void queryClient.invalidateQueries({ queryKey: ['security-events'] });
    },
    onError: (e) => setErrMsg(extractApiErrorMessage(e)),
  });

  const tamperMutation = useMutation({
    mutationFn: async () =>
      (
        await apiClient.post<SimulationOutcome>('/security/simulate/tampering', {
          capture_id: activeCaptureId,
        })
      ).data,
    onSuccess: (out) => {
      setErrMsg(null);
      setLastOutcome(out);
      void queryClient.invalidateQueries({ queryKey: ['simulated-packets'] });
      void queryClient.invalidateQueries({ queryKey: ['security-summary'] });
      void queryClient.invalidateQueries({ queryKey: ['security-events'] });
    },
    onError: (e) => setErrMsg(extractApiErrorMessage(e)),
  });

  const mitmMutation = useMutation({
    mutationFn: async () =>
      (await apiClient.post<SimulationOutcome>('/security/simulate/mitm')).data,
    onSuccess: (out) => {
      setErrMsg(null);
      setLastOutcome(out);
      void queryClient.invalidateQueries({ queryKey: ['security-summary'] });
      void queryClient.invalidateQueries({ queryKey: ['security-events'] });
    },
    onError: (e) => setErrMsg(extractApiErrorMessage(e)),
  });

  return (
    <div className="space-y-6">
      <div>
        <h1 className="font-display text-2xl font-bold text-[#111613]">
          Isolated Attack Simulator &amp; HNDL Packet Capture Lab
        </h1>
        <p className="text-xs text-[#58635B] mt-1">
          Educational cryptographic demonstration using synthetic payloads and isolated simulation sessions.
        </p>
      </div>

      <AlertBanner
        tone="warning"
        title="Strict Simulation Isolation Guarantee"
        message="Attack simulation endpoints never invoke the payment service and cannot alter real customer balances or ledger entries. Private keys and shared secrets are never exposed."
      />

      {errMsg && <AlertBanner tone="error" message={errMsg} />}

      {/* Control Workbench */}
      <Card>
        <CardHeader
          title="Adversary Simulation Controls"
          subtitle="Select an algorithm profile to capture a synthetic packet, then test Replay, Tampering, or MITM defenses"
        />
        <div className="p-5 space-y-4">
          <div className="flex flex-wrap items-center gap-3">
            <select
              value={profile}
              onChange={(e) =>
                setProfile(e.target.value as 'PQC_ML_KEM_768' | 'LEGACY_RSA_2048_COMPARISON')
              }
              className="qv-input w-auto py-2 text-xs font-medium"
            >
              <option value="PQC_ML_KEM_768">PQC Profile: ML-KEM-768 + ML-DSA-65 + AES-256-GCM</option>
              <option value="LEGACY_RSA_2048_COMPARISON">
                HNDL Comparison: Legacy RSA-2048 + ECDSA P-256
              </option>
            </select>

            <Button onClick={() => interceptMutation.mutate()} loading={interceptMutation.isPending}>
              <Radio className="h-4 w-4" />
              SIMULATE PACKET INTERCEPTION
            </Button>

            <Button
              variant="danger"
              disabled={!activeCaptureId}
              loading={replayMutation.isPending}
              onClick={() => replayMutation.mutate()}
            >
              <Repeat className="h-4 w-4" />
              SIMULATE REPLAY ATTACK
            </Button>

            <Button
              variant="danger"
              disabled={!activeCaptureId}
              loading={tamperMutation.isPending}
              onClick={() => tamperMutation.mutate()}
            >
              <ShieldX className="h-4 w-4" />
              SIMULATE CIPHERTEXT TAMPERING
            </Button>

            <Button
              variant="secondary"
              loading={mitmMutation.isPending}
              onClick={() => mitmMutation.mutate()}
            >
              <ShieldAlert className="h-4 w-4 text-[#B45309]" />
              SIMULATE MITM KEY SUBSTITUTION
            </Button>
          </div>

          {lastOutcome && (
            <AlertBanner
              tone={lastOutcome.rejected ? 'error' : 'info'}
              title={`${lastOutcome.simulation_type}: ${lastOutcome.banner}`}
              message={`${lastOutcome.reason} (Real customer balances unaffected: ${String(lastOutcome.real_balances_unaffected)})`}
            />
          )}
        </div>
      </Card>

      {/* Packet Inspector + HNDL Capture Archive */}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        <Card className="lg:col-span-1">
          <CardHeader title="HNDL Captured Packets" subtitle="Synthetic encrypted archives" />
          <div className="p-3 space-y-2 max-h-[480px] overflow-y-auto">
            {packetsQuery.isLoading ? (
              <Spinner label="Loading captures..." />
            ) : !packetsQuery.data?.length ? (
              <EmptyState
                title="No packets captured"
                description="Click SIMULATE PACKET INTERCEPTION above to generate and capture a synthetic encrypted envelope."
              />
            ) : (
              packetsQuery.data.map((pkt) => (
                <button
                  key={pkt.capture_id}
                  type="button"
                  onClick={() => setSelectedCaptureId(pkt.capture_id)}
                  className={`w-full text-left rounded-xl border p-3 transition-colors cursor-pointer ${
                    pkt.capture_id === activeCaptureId
                      ? 'border-[#1D4734] bg-[#1D4734] text-white'
                      : 'border-[#DCE3DA] bg-[#F7F8F5] text-[#111613] hover:bg-[#E4E8E3]'
                  }`}
                >
                  <div className="flex items-center justify-between gap-2">
                    <span className="font-mono text-xs font-semibold">{pkt.capture_id}</span>
                    <Badge tone={pkt.kem_algorithm.includes('RSA') ? 'rose' : 'emerald'}>
                      {pkt.kem_algorithm.includes('RSA') ? 'LEGACY' : 'ML-KEM-768'}
                    </Badge>
                  </div>
                  <div
                    className={`text-[11px] mt-1 ${
                      pkt.capture_id === activeCaptureId ? 'text-white/75' : 'text-[#58635B]'
                    }`}
                  >
                    {pkt.ciphertext_size_bytes} bytes · Replays: {pkt.replayed_count}
                  </div>
                </button>
              ))
            )}
          </div>
        </Card>

        <Card className="lg:col-span-2">
          <CardHeader
            title="Intercepted Packet Inspector"
            subtitle="Harvest Now, Decrypt Later (HNDL) synthetic capture view"
            action={<FileLock2 className="h-4 w-4 text-[#1D4734]" />}
          />
          <div className="p-5">
            {!activePacket ? (
              <EmptyState
                title="Select or capture a packet"
                description="Inspect intercepted envelope metadata, ciphertext bytes, and HNDL assessment."
              />
            ) : (
              <div className="space-y-4">
                <AlertBanner tone="info" message={activePacket.security_notice} />

                <div className="grid grid-cols-1 sm:grid-cols-2 gap-3 text-xs">
                  <div className="rounded-xl bg-[#F7F8F5] border border-[#DCE3DA] p-3">
                    <div className="text-[#58635B]">Sender Label</div>
                    <div className="font-mono font-semibold text-[#111613] mt-0.5">
                      {activePacket.sender_label}
                    </div>
                  </div>
                  <div className="rounded-xl bg-[#F7F8F5] border border-[#DCE3DA] p-3">
                    <div className="text-[#58635B]">Destination Server</div>
                    <div className="font-mono font-semibold text-[#111613] mt-0.5">
                      {activePacket.receiver_label}
                    </div>
                  </div>
                  <div className="rounded-xl bg-[#F7F8F5] border border-[#DCE3DA] p-3">
                    <div className="text-[#58635B]">KEM / Signature / AEAD</div>
                    <div className="font-mono font-semibold text-[#1D4734] mt-0.5">
                      {activePacket.kem_algorithm} · {activePacket.sig_algorithm} ·{' '}
                      {activePacket.encryption_algorithm}
                    </div>
                  </div>
                  <div className="rounded-xl bg-[#F7F8F5] border border-[#DCE3DA] p-3">
                    <div className="text-[#58635B]">Session ID / Size / Timestamp</div>
                    <div className="font-mono text-[#111613] mt-0.5">
                      {activePacket.sim_session_id} · {activePacket.ciphertext_size_bytes} B ·{' '}
                      {formatDateTime(activePacket.captured_at)}
                    </div>
                  </div>
                </div>

                <div className="rounded-xl bg-[#111613] text-[#E4E8E3] p-4">
                  <div className="flex items-center justify-between text-xs mb-1.5">
                    <span className="font-semibold text-white">
                      Captured AES-256-GCM Ciphertext (Base64 — NOT Plaintext)
                    </span>
                    <Badge tone="amber">{activePacket.interception_status}</Badge>
                  </div>
                  <pre className="text-[11px] font-mono text-[#E09B6B] break-all whitespace-pre-wrap">
                    {activePacket.ciphertext_b64}
                  </pre>
                </div>

                <div className="rounded-xl border border-[#DCE3DA] bg-[#F7F8F5] p-3.5 text-xs">
                  <div className="font-semibold text-[#111613] mb-1">
                    HNDL Security Assessment ({activePacket.sensitivity_classification})
                  </div>
                  <p className="text-[#2F3A33] leading-relaxed">{activePacket.hndl_assessment}</p>
                </div>
              </div>
            )}
          </div>
        </Card>
      </div>
    </div>
  );
};
