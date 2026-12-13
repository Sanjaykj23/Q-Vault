import React, { useEffect, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import {
  Copy,
  Cpu,
  KeyRound,
  Radio,
  Repeat,
  ShieldAlert,
  ShieldX,
  Wifi,
  WifiOff,
} from 'lucide-react';
import { apiClient } from '../../services/api';
import { QVaultWebSocketClient } from '../../services/websocket';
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

export const LiveInterceptorPage: React.FC = () => {
  const navigate = useNavigate();
  const queryClient = useQueryClient();

  const [wsLive, setWsLive] = useState(false);
  const [selectedCaptureId, setSelectedCaptureId] = useState<string>('');
  const [guessedKeyHex, setGuessedKeyHex] = useState<string>('');
  const [outcome, setOutcome] = useState<SimulationOutcome | null>(null);
  const [errMsg, setErrMsg] = useState<string | null>(null);
  const [copiedLabel, setCopiedLabel] = useState<string | null>(null);

  const packetsQuery = useQuery({
    queryKey: ['live-wire-packets'],
    queryFn: async () => (await apiClient.get<SimulatedPacket[]>('/security/packets?limit=50')).data,
    refetchInterval: 4000,
  });

  useEffect(() => {
    const ws = new QVaultWebSocketClient(
      '/ws/security',
      (msg) => {
        if (msg.type === 'LIVE_PACKET_INTERCEPTED' || msg.type === 'SECURITY_EVENT') {
          void queryClient.invalidateQueries({ queryKey: ['live-wire-packets'] });
          void queryClient.invalidateQueries({ queryKey: ['security-summary'] });
        }
      },
      setWsLive,
    );
    ws.connect();
    return () => ws.disconnect();
  }, [queryClient]);

  const packets = packetsQuery.data ?? [];
  const activeCaptureId = selectedCaptureId || packets[0]?.capture_id || '';
  const activePacket = packets.find((p) => p.capture_id === activeCaptureId);

  const decryptMutation = useMutation({
    mutationFn: async () =>
      (
        await apiClient.post<SimulationOutcome>('/security/simulate/decrypt-attempt', {
          capture_id: activeCaptureId,
          guessed_key_hex: guessedKeyHex.trim() || undefined,
        })
      ).data,
    onSuccess: (res) => {
      setErrMsg(null);
      setOutcome(res);
      void queryClient.invalidateQueries({ queryKey: ['security-summary'] });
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
    onSuccess: (res) => {
      setErrMsg(null);
      setOutcome(res);
      void queryClient.invalidateQueries({ queryKey: ['live-wire-packets'] });
      void queryClient.invalidateQueries({ queryKey: ['security-summary'] });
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
    onSuccess: (res) => {
      setErrMsg(null);
      setOutcome(res);
      void queryClient.invalidateQueries({ queryKey: ['live-wire-packets'] });
      void queryClient.invalidateQueries({ queryKey: ['security-summary'] });
    },
    onError: (e) => setErrMsg(extractApiErrorMessage(e)),
  });

  const mitmMutation = useMutation({
    mutationFn: async () =>
      (await apiClient.post<SimulationOutcome>('/security/simulate/mitm')).data,
    onSuccess: (res) => {
      setErrMsg(null);
      setOutcome(res);
      void queryClient.invalidateQueries({ queryKey: ['security-summary'] });
    },
    onError: (e) => setErrMsg(extractApiErrorMessage(e)),
  });

  const copyText = async (label: string, text: string) => {
    await navigator.clipboard.writeText(text);
    setCopiedLabel(label);
    window.setTimeout(() => setCopiedLabel(null), 1800);
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="font-display text-2xl font-bold text-[#111613]">
            Live Adversary Wiretap &amp; Active Attack Console
          </h1>
          <p className="text-xs text-[#58635B] mt-1">
            Watch live transfers from another browser appear here in real time, capture the PQC
            key/ciphertext metadata, and test active decryption, replay, tampering, and MITM attacks.
          </p>
        </div>
        <Badge tone={wsLive ? 'emerald' : 'amber'}>
          {wsLive ? <Wifi className="h-3.5 w-3.5" /> : <WifiOff className="h-3.5 w-3.5" />}
          {wsLive ? 'Wiretap WebSocket Listening' : 'Polling Fallback (4s)'}
        </Badge>
      </div>

      <AlertBanner
        tone="info"
        title="Two-Browser Live Interception Instructions"
        message="Keep this page open in Browser 2 (logged in as Security Auditor or Admin). In Browser 1 (logged in as Customer A), send money to Customer B. The sealed PQC wire packet (WIRE-...) will appear here immediately. Adversary actions below run against the intercepted wire packet without altering real customer balances."
      />

      {errMsg && <AlertBanner tone="error" message={errMsg} />}

      {outcome && (
        <AlertBanner
          tone={outcome.rejected ? 'error' : 'info'}
          title={`${outcome.simulation_type}: ${outcome.banner}`}
          message={`${outcome.reason} (Real customer balances unaffected: ${String(outcome.real_balances_unaffected)})`}
        />
      )}

      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        {/* Live Wire Feed */}
        <Card className="lg:col-span-1">
          <CardHeader
            title="Live Intercepted Wire Feed"
            subtitle="Real-time transfers + lab captures"
            action={<Radio className="h-4 w-4 text-[#B91C1C] animate-pulse" />}
          />
          <div className="p-3 space-y-2 max-h-[600px] overflow-y-auto">
            {packetsQuery.isLoading ? (
              <Spinner label="Listening on wire..." />
            ) : packets.length === 0 ? (
              <EmptyState
                title="Waiting for live transfers..."
                description="Initiate a transfer from Customer A to Customer B in another browser tab/window to intercept it live."
              />
            ) : (
              packets.map((pkt) => {
                const isLiveWire = pkt.capture_id.startsWith('WIRE-');
                const isSelected = pkt.capture_id === activeCaptureId;
                return (
                  <button
                    key={pkt.capture_id}
                    type="button"
                    onClick={() => setSelectedCaptureId(pkt.capture_id)}
                    className={`w-full text-left rounded-xl border p-3 transition-colors cursor-pointer ${
                      isSelected
                        ? 'border-[#1D4734] bg-[#1D4734] text-white'
                        : 'border-[#DCE3DA] bg-[#F7F8F5] text-[#111613] hover:bg-[#E4E8E3]'
                    }`}
                  >
                    <div className="flex items-center justify-between gap-2">
                      <span className="font-mono text-xs font-semibold">{pkt.capture_id}</span>
                      <Badge tone={isLiveWire ? 'rose' : 'slate'}>
                        {isLiveWire ? 'LIVE WIRE' : 'SIMULATION'}
                      </Badge>
                    </div>
                    <div
                      className={`text-[11px] mt-1 truncate ${
                        isSelected ? 'text-white/85' : 'text-[#2F3A33]'
                      }`}
                    >
                      {pkt.sender_label} → {pkt.receiver_label}
                    </div>
                    <div
                      className={`text-[10px] mt-0.5 ${
                        isSelected ? 'text-white/65' : 'text-[#58635B]'
                      }`}
                    >
                      {pkt.ciphertext_size_bytes} B · {formatDateTime(pkt.captured_at)}
                    </div>
                  </button>
                );
              })
            )}
          </div>
        </Card>

        {/* Active Adversary Actions & Key/Ciphertext Inspector */}
        <Card className="lg:col-span-2">
          <CardHeader
            title="Adversary Exploitation Workbench"
            subtitle="Inspect captured key metadata & ciphertext, then execute active attacks"
            action={
              activePacket && (
                <Button
                  variant="secondary"
                  className="text-xs py-1.5 px-3"
                  onClick={() =>
                    navigate(
                      `/auditor/quantum-estimator?artifact=${encodeURIComponent(activePacket.capture_id)}`,
                    )
                  }
                >
                  <Cpu className="h-3.5 w-3.5" />
                  Analyze in Quantum Estimator
                </Button>
              )
            }
          />
          <div className="p-5 space-y-5">
            {!activePacket ? (
              <EmptyState
                title="No wire packet selected"
                description="Send a transfer in Browser 1 or select an intercepted packet on the left."
              />
            ) : (
              <>
                <div className="grid grid-cols-1 sm:grid-cols-2 gap-3 text-xs">
                  <div className="rounded-xl border border-[#DCE3DA] bg-[#F7F8F5] p-3">
                    <div className="text-[#58635B]">Intercepted Key ID (Public Metadata)</div>
                    <div className="mt-1 flex items-center justify-between gap-2">
                      <span className="font-mono font-semibold text-[#1D4734] truncate">
                        {activePacket.key_id}
                      </span>
                      <button
                        type="button"
                        onClick={() => void copyText('key', activePacket.key_id)}
                        className="text-[#1D4734] hover:opacity-75 shrink-0 cursor-pointer"
                        title="Copy Key ID"
                      >
                        <Copy className="h-3.5 w-3.5" />
                      </button>
                    </div>
                  </div>
                  <div className="rounded-xl border border-[#DCE3DA] bg-[#F7F8F5] p-3">
                    <div className="text-[#58635B]">Capture ID / Algorithms</div>
                    <div className="mt-1 flex items-center justify-between gap-2">
                      <span className="font-mono font-semibold text-[#111613] truncate">
                        {activePacket.capture_id} ({activePacket.kem_algorithm})
                      </span>
                      <button
                        type="button"
                        onClick={() => void copyText('capture', activePacket.capture_id)}
                        className="text-[#1D4734] hover:opacity-75 shrink-0 cursor-pointer"
                        title="Copy Capture ID"
                      >
                        <Copy className="h-3.5 w-3.5" />
                      </button>
                    </div>
                  </div>
                </div>

                <div className="rounded-xl bg-[#111613] text-[#E4E8E3] p-4">
                  <div className="flex items-center justify-between gap-2 mb-1.5 text-xs">
                    <span className="font-semibold text-white">
                      Intercepted AES-256-GCM Ciphertext (Copy &amp; Paste into Quantum Estimator)
                    </span>
                    <button
                      type="button"
                      onClick={() => void copyText('ciphertext', activePacket.ciphertext_b64)}
                      className="inline-flex items-center gap-1 text-[#E09B6B] hover:underline cursor-pointer"
                    >
                      <Copy className="h-3.5 w-3.5" />
                      {copiedLabel === 'ciphertext' ? 'Copied!' : 'Copy Ciphertext'}
                    </button>
                  </div>
                  <pre className="text-[11px] font-mono text-[#E09B6B] break-all whitespace-pre-wrap">
                    {activePacket.ciphertext_b64}
                  </pre>
                </div>

                {/* Live Adversary Attack Controls */}
                <div className="rounded-2xl border border-[#FECACA] bg-[#FEF2F2] p-4 space-y-3">
                  <div className="text-xs font-semibold text-[#991B1B]">
                    Execute Live Attacks Against This Intercepted Transfer
                  </div>
                  <div className="flex flex-col sm:flex-row gap-2">
                    <input
                      type="text"
                      value={guessedKeyHex}
                      onChange={(e) => setGuessedKeyHex(e.target.value)}
                      placeholder="Optional 64-char hex 256-bit key guess (leave blank for random guess)"
                      className="qv-input flex-1 font-mono text-xs"
                    />
                    <Button
                      variant="danger"
                      loading={decryptMutation.isPending}
                      onClick={() => decryptMutation.mutate()}
                    >
                      <KeyRound className="h-4 w-4" />
                      Attempt Decryption
                    </Button>
                  </div>

                  <div className="flex flex-wrap gap-2.5 pt-1">
                    <Button
                      variant="danger"
                      loading={replayMutation.isPending}
                      onClick={() => replayMutation.mutate()}
                    >
                      <Repeat className="h-4 w-4" />
                      Replay Captured Packet
                    </Button>
                    <Button
                      variant="danger"
                      loading={tamperMutation.isPending}
                      onClick={() => tamperMutation.mutate()}
                    >
                      <ShieldX className="h-4 w-4" />
                      Tamper Transfer Ciphertext
                    </Button>
                    <Button
                      variant="secondary"
                      loading={mitmMutation.isPending}
                      onClick={() => mitmMutation.mutate()}
                    >
                      <ShieldAlert className="h-4 w-4 text-[#B45309]" />
                      Inject Rogue ML-KEM Key (MITM)
                    </Button>
                  </div>
                </div>
              </>
            )}
          </div>
        </Card>
      </div>
    </div>
  );
};
