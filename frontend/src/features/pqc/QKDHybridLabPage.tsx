import React, { useMemo, useState } from 'react';
import { useMutation, useQuery } from '@tanstack/react-query';
import {
  Activity,
  AlertTriangle,
  CheckCircle2,
  Cpu,
  KeyRound,
  Lock,
  Radio,
  Server,
  ShieldAlert,
  ShieldCheck,
  Zap,
} from 'lucide-react';
import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  ReferenceLine,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import { cryptoService } from '../../services/crypto';
import {
  AlertBanner,
  Badge,
  Button,
  Card,
  CardHeader,
  EmptyState,
  Spinner,
  StatTile,
} from '../../components/ui/primitives';
import { extractApiErrorMessage } from '../../utils/format';
import type { QKDLinkState, QKDTrafficPriority } from '../../types';

const PRIORITY_OPTIONS: { value: QKDTrafficPriority; label: string; hint: string }[] = [
  { value: 'ROUTINE', label: 'ROUTINE', hint: 'Always uses PQC-only (never spends scarce QKD pool)' },
  { value: 'HIGH', label: 'HIGH', hint: 'Uses Hybrid QKD+PQC only when pool > critical reserve' },
  { value: 'CRITICAL', label: 'CRITICAL', hint: 'Treasury / interbank traffic; allowed to tap reserved QKD keys' },
];

const LINK_STATES: QKDLinkState[] = ['UP', 'DEGRADED', 'DOWN', 'UNKNOWN'];

function modeBadgeTone(mode: string): 'emerald' | 'amber' | 'rose' | 'blue' | 'slate' {
  if (mode === 'HYBRID_QKD_PQC') return 'emerald';
  if (mode === 'PQC_FALLBACK') return 'amber';
  if (mode === 'PQC_ONLY') return 'blue';
  return 'slate';
}

export const QKDHybridLabPage: React.FC = () => {
  const statusQuery = useQuery({
    queryKey: ['qkd-status'],
    queryFn: cryptoService.getQkdStatus,
  });

  // BB84 interactive parameters
  const [rounds, setRounds] = useState(10000);
  const [testFraction, setTestFraction] = useState(0.2);
  const [photonLoss, setPhotonLoss] = useState(0.02);
  const [bitFlip, setBitFlip] = useState(0.0);
  const [eveProb, setEveProb] = useState(0.0);
  const [qberThreshold, setQberThreshold] = useState(11.0);

  // Hybrid Handshake & ETSI KME interactive parameters
  const [priority, setPriority] = useState<QKDTrafficPriority>('CRITICAL');
  const [linkState, setLinkState] = useState<QKDLinkState>('UP');
  const [hybridEveProb, setHybridEveProb] = useState(0.0);
  const [kmePoolKeys, setKmePoolKeys] = useState(6);

  const [bb84Err, setBb84Err] = useState<string | null>(null);
  const [hybridErr, setHybridErr] = useState<string | null>(null);

  const bb84Mutation = useMutation({
    mutationFn: cryptoService.simulateBb84,
    onSuccess: () => setBb84Err(null),
    onError: (e) => setBb84Err(extractApiErrorMessage(e)),
  });

  const hybridMutation = useMutation({
    mutationFn: cryptoService.simulateHybridHandshake,
    onSuccess: () => setHybridErr(null),
    onError: (e) => setHybridErr(extractApiErrorMessage(e)),
  });

  const bb84Data = bb84Mutation.data;
  const hybridData = hybridMutation.data;

  const qberChartData = useMemo(() => {
    if (!bb84Data || bb84Data.qber_percent === null) return [];
    return [
      {
        metric: 'Observed QBER',
        percent: Number(bb84Data.qber_percent.toFixed(2)),
        fill: bb84Data.failover_decision.accept_qkd ? '#1D4734' : '#B91C1C',
      },
      {
        metric: '95% CI Upper',
        percent: Number((bb84Data.qber_ci95_upper_percent ?? bb84Data.qber_percent).toFixed(2)),
        fill: bb84Data.failover_decision.accept_qkd ? '#849FA8' : '#E09B6B',
      },
      {
        metric: 'Threshold',
        percent: qberThreshold,
        fill: '#D4A017',
      },
    ];
  }, [bb84Data, qberThreshold]);

  if (statusQuery.isLoading) {
    return <Spinner label="Loading Phase 2 QKD, ETSI GS QKD 014 & Hybrid KMS status..." />;
  }

  const status = statusQuery.data;

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <div className="flex items-center gap-2">
            <Radio className="h-5 w-5 text-[#1D4734]" />
            <h1 className="font-display text-2xl font-bold text-[#111613]">
              Phase 2 QKD &amp; Hybrid KMS Lab
            </h1>
          </div>
          <p className="text-xs text-[#58635B] mt-1">
            Integrated Phase 2 BB84 quantum channel simulator, ETSI GS QKD 014 KME trace runner,
            QBER failover monitor, and ML-KEM-768 + HKDF-SHA256 Hybrid Key Manager.
          </p>
        </div>
        <div className="flex items-center gap-2">
          <Badge tone={status?.hardware_kme_configured ? 'emerald' : 'amber'}>
            {status?.provider_status_code ?? 'UNCONFIGURED'}
          </Badge>
          <Badge tone="blue">{status?.etsi_standard_target ?? 'ETSI GS QKD 014 V1.1.1'}</Badge>
        </div>
      </div>

      {statusQuery.isError && (
        <AlertBanner tone="error" title="Status Unavailable" message={extractApiErrorMessage(statusQuery.error)} />
      )}

      {status && (
        <>
          <AlertBanner
            tone="info"
            title="Hardware QKD vs. Isolated Protocol Simulation Disclosure"
            message={status.honesty_disclosure}
          />

          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
            <StatTile
              tone="sand"
              tag={status.hardware_kme_configured ? 'mTLS LIVE' : 'PLACEHOLDER'}
              label="Hardware KME Provider"
              value={status.hardware_kme_configured ? 'Active (mTLS)' : 'Not Configured'}
              sublabel={status.provider_name}
              icon={<Server className="h-4 w-4" />}
            />
            <StatTile
              tone="teal"
              tag="SHOR-PRESKILL"
              label="Failover QBER Threshold"
              value={`${status.default_qber_threshold_percent}%`}
              sublabel="95% Wilson CI upper bound"
              icon={<Activity className="h-4 w-4" />}
            />
            <StatTile
              tone="rose"
              tag="RESERVED"
              label="Critical Pool Reserve"
              value={`${status.critical_key_reserve} Keys`}
              sublabel="Protected for CRITICAL traffic"
              icon={<KeyRound className="h-4 w-4" />}
            />
            <StatTile
              tone="copper"
              tag="SCHEDULER"
              label="Priority Policy Tiers"
              value={status.supported_priorities.join(' · ')}
              sublabel="Adaptive QKD admission policy"
              icon={<Zap className="h-4 w-4" />}
            />
          </div>
        </>
      )}

      {/* Section 1: BB84 Optical Channel & Eve Eavesdropper Simulator */}
      <Card>
        <CardHeader
          title="1. BB84 Quantum Channel & Eve Intercept-Resend Simulator"
          subtitle="Simulates qubit transmission, basis sifting, optical loss, and active eavesdropping. Never emits encryption keys."
          action={
            <div className="flex flex-wrap gap-2">
              <Button
                variant="secondary"
                className="px-3 py-1.5 text-xs"
                onClick={() => {
                  setEveProb(0);
                  setBitFlip(0);
                  setPhotonLoss(0.02);
                  bb84Mutation.mutate({
                    rounds,
                    test_fraction: testFraction,
                    photon_loss_probability: 0.02,
                    bit_flip_probability: 0,
                    eve_interception_probability: 0,
                    qber_threshold_percent: qberThreshold,
                  });
                }}
              >
                Preset: Clean Channel
              </Button>
              <Button
                variant="danger"
                className="px-3 py-1.5 text-xs"
                onClick={() => {
                  setEveProb(1);
                  bb84Mutation.mutate({
                    rounds,
                    test_fraction: testFraction,
                    photon_loss_probability: photonLoss,
                    bit_flip_probability: bitFlip,
                    eve_interception_probability: 1,
                    qber_threshold_percent: qberThreshold,
                  });
                }}
              >
                <ShieldAlert className="h-3.5 w-3.5" />
                Preset: 100% Eve Attack
              </Button>
            </div>
          }
        />

        <div className="p-5 grid grid-cols-1 lg:grid-cols-3 gap-6">
          <div className="space-y-4">
            <div>
              <div className="flex justify-between text-xs text-[#2F3A33] mb-1">
                <span>Eve Intercept Probability</span>
                <span className="font-mono font-semibold text-[#111613]">
                  {(eveProb * 100).toFixed(0)}%
                </span>
              </div>
              <input
                type="range"
                min={0}
                max={1}
                step={0.05}
                value={eveProb}
                onChange={(e) => setEveProb(Number(e.target.value))}
                className="w-full accent-[#1D4734]"
              />
              <p className="text-[11px] text-[#58635B] mt-0.5">
                Full intercept-resend pushes QBER near 25%, exceeding the 11% threshold.
              </p>
            </div>

            <div>
              <div className="flex justify-between text-xs text-[#2F3A33] mb-1">
                <span>Photon Loss Probability</span>
                <span className="font-mono font-semibold text-[#111613]">
                  {(photonLoss * 100).toFixed(0)}%
                </span>
              </div>
              <input
                type="range"
                min={0}
                max={0.8}
                step={0.02}
                value={photonLoss}
                onChange={(e) => setPhotonLoss(Number(e.target.value))}
                className="w-full accent-[#849FA8]"
              />
            </div>

            <div>
              <div className="flex justify-between text-xs text-[#2F3A33] mb-1">
                <span>Channel Depolarization Noise</span>
                <span className="font-mono font-semibold text-[#111613]">
                  {(bitFlip * 100).toFixed(1)}%
                </span>
              </div>
              <input
                type="range"
                min={0}
                max={0.25}
                step={0.01}
                value={bitFlip}
                onChange={(e) => setBitFlip(Number(e.target.value))}
                className="w-full accent-[#E09B6B]"
              />
            </div>

            <div className="grid grid-cols-2 gap-3">
              <div>
                <label className="block text-xs font-medium text-[#2F3A33] mb-1">Photonic Rounds</label>
                <input
                  type="number"
                  min={256}
                  max={50000}
                  step={500}
                  value={rounds}
                  onChange={(e) => setRounds(Math.min(50000, Math.max(256, Number(e.target.value) || 256)))}
                  className="qv-input py-1.5 text-sm"
                />
              </div>
              <div>
                <label className="block text-xs font-medium text-[#2F3A33] mb-1">QBER Limit (%)</label>
                <input
                  type="number"
                  min={1}
                  max={25}
                  step={0.5}
                  value={qberThreshold}
                  onChange={(e) => setQberThreshold(Math.min(25, Math.max(1, Number(e.target.value) || 11)))}
                  className="qv-input py-1.5 text-sm"
                />
              </div>
            </div>

            <div>
              <div className="flex justify-between text-xs text-[#2F3A33] mb-1">
                <span>Sifted Disclosure Sample</span>
                <span className="font-mono font-semibold text-[#111613]">
                  {(testFraction * 100).toFixed(0)}%
                </span>
              </div>
              <input
                type="range"
                min={0.05}
                max={0.5}
                step={0.05}
                value={testFraction}
                onChange={(e) => setTestFraction(Number(e.target.value))}
                className="w-full accent-[#58635B]"
              />
            </div>

            <Button
              className="w-full"
              loading={bb84Mutation.isPending}
              onClick={() =>
                bb84Mutation.mutate({
                  rounds,
                  test_fraction: testFraction,
                  photon_loss_probability: photonLoss,
                  bit_flip_probability: bitFlip,
                  eve_interception_probability: eveProb,
                  qber_threshold_percent: qberThreshold,
                })
              }
            >
              <Activity className="h-4 w-4" />
              Run BB84 Channel Simulation
            </Button>

            {bb84Err && <AlertBanner tone="error" message={bb84Err} />}
          </div>

          <div className="lg:col-span-2">
            {!bb84Data ? (
              <EmptyState
                icon={<Radio className="h-6 w-6" />}
                title="No BB84 Telemetry Run Yet"
                description="Adjust Eve interception or fiber loss parameters on the left and run the BB84 simulator to inspect QBER, 95% confidence bounds, and FailoverMonitor decisions."
              />
            ) : (
              <div className="space-y-4">
                <AlertBanner
                  tone={bb84Data.failover_decision.accept_qkd ? 'success' : 'error'}
                  title={`FailoverMonitor Verdict: ${bb84Data.failover_decision.mode} (${bb84Data.failover_decision.severity})`}
                  message={bb84Data.failover_decision.reason}
                />

                <div className="grid grid-cols-2 sm:grid-cols-4 gap-3">
                  <div className="rounded-xl bg-[#F7F8F5] border border-[#DCE3DA] p-3">
                    <p className="text-[11px] text-[#58635B]">Photons Received</p>
                    <p className="font-display text-base font-semibold text-[#111613]">
                      {bb84Data.photons_received.toLocaleString()} / {bb84Data.rounds_requested.toLocaleString()}
                    </p>
                  </div>
                  <div className="rounded-xl bg-[#F7F8F5] border border-[#DCE3DA] p-3">
                    <p className="text-[11px] text-[#58635B]">Sifted / Disclosed</p>
                    <p className="font-display text-base font-semibold text-[#111613]">
                      {bb84Data.sifted_bits.toLocaleString()} / {bb84Data.disclosed_test_bits.toLocaleString()}
                    </p>
                  </div>
                  <div className="rounded-xl bg-[#F7F8F5] border border-[#DCE3DA] p-3">
                    <p className="text-[11px] text-[#58635B]">Observed QBER</p>
                    <p
                      className={`font-display text-base font-semibold ${
                        bb84Data.failover_decision.accept_qkd ? 'text-[#1D4734]' : 'text-[#B91C1C]'
                      }`}
                    >
                      {bb84Data.qber_percent !== null ? `${bb84Data.qber_percent.toFixed(2)}%` : 'Insufficient'}
                    </p>
                  </div>
                  <div className="rounded-xl bg-[#F7F8F5] border border-[#DCE3DA] p-3">
                    <p className="text-[11px] text-[#58635B]">95% Wilson CI</p>
                    <p className="font-display text-base font-semibold text-[#111613]">
                      {bb84Data.qber_ci95_lower_percent !== null && bb84Data.qber_ci95_upper_percent !== null
                        ? `${bb84Data.qber_ci95_lower_percent.toFixed(2)}% – ${bb84Data.qber_ci95_upper_percent.toFixed(2)}%`
                        : 'N/A'}
                    </p>
                  </div>
                </div>

                {qberChartData.length > 0 && (
                  <div className="h-52 w-full rounded-xl bg-[#FAFBF9] border border-[#DCE3DA] p-3">
                    <ResponsiveContainer width="100%" height="100%">
                      <BarChart data={qberChartData} margin={{ top: 10, right: 20, left: 0, bottom: 5 }}>
                        <CartesianGrid strokeDasharray="3 3" stroke="#E2E8E0" />
                        <XAxis dataKey="metric" stroke="#58635B" fontSize={12} />
                        <YAxis stroke="#58635B" fontSize={12} unit="%" domain={[0, 35]} />
                        <Tooltip
                          contentStyle={{
                            backgroundColor: '#FFFFFF',
                            borderColor: '#CFD7CE',
                            borderRadius: '0.75rem',
                            color: '#111613',
                          }}
                        />
                        <ReferenceLine y={qberThreshold} stroke="#B45309" strokeDasharray="4 4" />
                        <Bar dataKey="percent" radius={[6, 6, 0, 0]}>
                          {qberChartData.map((entry) => (
                            <Cell key={entry.metric} fill={entry.fill} />
                          ))}
                        </Bar>
                      </BarChart>
                    </ResponsiveContainer>
                  </div>
                )}

                <p className="text-[11px] text-[#58635B] flex items-center gap-1.5">
                  <Lock className="h-3.5 w-3.5 text-[#1D4734]" />
                  <span>
                    {bb84Data.telemetry_notice} · Recorded security event{' '}
                    <span className="font-mono text-[#111613]">{bb84Data.event_id}</span>
                  </span>
                </p>
              </div>
            )}
          </div>
        </div>
      </Card>

      {/* Section 2: Hybrid QKD + ML-KEM-768 Key Agreement & ETSI GS QKD 014 KME Trace */}
      <Card>
        <CardHeader
          title="2. Hybrid QKD + ML-KEM-768 Handshake & ETSI GS QKD 014 KME Runner"
          subtitle="Runs a live paired master/slave handshake combining an isolated ETSI GS QKD 014 KME test pool with real liboqs ML-KEM-768 + ML-DSA-65 + HKDF-SHA256."
        />

        <div className="p-5 grid grid-cols-1 lg:grid-cols-3 gap-6">
          <div className="space-y-4">
            <div>
              <label className="block text-xs font-medium text-[#2F3A33] mb-1.5">
                Traffic Priority Tier
              </label>
              <div className="space-y-2">
                {PRIORITY_OPTIONS.map((opt) => (
                  <button
                    key={opt.value}
                    type="button"
                    onClick={() => setPriority(opt.value)}
                    className={`w-full text-left rounded-xl border px-3.5 py-2.5 transition cursor-pointer ${
                      priority === opt.value
                        ? 'border-[#1D4734] bg-[#1D4734] text-white'
                        : 'border-[#DCE3DA] bg-[#F7F8F5] text-[#111613] hover:bg-[#E4E8E3]'
                    }`}
                  >
                    <div className="flex items-center justify-between">
                      <span className="text-xs font-semibold">{opt.label}</span>
                      {priority === opt.value && <Badge tone="amber">Selected</Badge>}
                    </div>
                    <p
                      className={`text-[11px] mt-0.5 ${
                        priority === opt.value ? 'text-white/75' : 'text-[#58635B]'
                      }`}
                    >
                      {opt.hint}
                    </p>
                  </button>
                ))}
              </div>
            </div>

            <div className="grid grid-cols-2 gap-3">
              <div>
                <label className="block text-xs font-medium text-[#2F3A33] mb-1">
                  Quantum Link State
                </label>
                <select
                  value={linkState}
                  onChange={(e) => setLinkState(e.target.value as QKDLinkState)}
                  className="qv-input py-2 text-sm"
                >
                  {LINK_STATES.map((s) => (
                    <option key={s} value={s}>
                      {s}
                    </option>
                  ))}
                </select>
              </div>
              <div>
                <label className="block text-xs font-medium text-[#2F3A33] mb-1">
                  KME Key Pool (keys)
                </label>
                <input
                  type="number"
                  min={0}
                  max={20}
                  value={kmePoolKeys}
                  onChange={(e) => setKmePoolKeys(Math.min(20, Math.max(0, Number(e.target.value) || 0)))}
                  className="qv-input py-2 text-sm"
                />
              </div>
            </div>

            <div>
              <div className="flex justify-between text-xs text-[#2F3A33] mb-1">
                <span>Handshake Eve Probability</span>
                <span className="font-mono font-semibold text-[#111613]">
                  {(hybridEveProb * 100).toFixed(0)}%
                </span>
              </div>
              <input
                type="range"
                min={0}
                max={1}
                step={0.1}
                value={hybridEveProb}
                onChange={(e) => setHybridEveProb(Number(e.target.value))}
                className="w-full accent-[#1D4734]"
              />
            </div>

            <Button
              className="w-full"
              loading={hybridMutation.isPending}
              onClick={() =>
                hybridMutation.mutate({
                  priority,
                  link_state: linkState,
                  eve_interception_probability: hybridEveProb,
                  photon_loss_probability: photonLoss,
                  bit_flip_probability: bitFlip,
                  rounds: Math.min(rounds, 12000),
                  kme_pool_keys: kmePoolKeys,
                  qber_threshold_percent: qberThreshold,
                })
              }
            >
              <Zap className="h-4 w-4" />
              Execute Hybrid QKD + PQC Handshake
            </Button>

            {hybridErr && <AlertBanner tone="error" message={hybridErr} />}
          </div>

          <div className="lg:col-span-2">
            {!hybridData ? (
              <EmptyState
                icon={<Server className="h-6 w-6" />}
                title="No Hybrid Handshake Executed Yet"
                description="Choose a traffic priority, KME key pool size, link state, and Eve probability to observe live PriorityScheduler + HybridKeyManager + ETSI GS QKD 014 master/slave derivation."
              />
            ) : (
              <div className="space-y-4">
                <div className="flex flex-wrap items-center justify-between gap-3 rounded-xl bg-[#F7F8F5] border border-[#DCE3DA] p-4">
                  <div className="flex items-center gap-3">
                    {hybridData.mode === 'HYBRID_QKD_PQC' ? (
                      <ShieldCheck className="h-6 w-6 text-[#1D4734]" />
                    ) : (
                      <AlertTriangle className="h-6 w-6 text-[#B45309]" />
                    )}
                    <div>
                      <div className="flex items-center gap-2">
                        <span className="font-display text-sm font-semibold text-[#111613]">
                          Negotiated Session Mode:
                        </span>
                        <Badge tone={modeBadgeTone(hybridData.mode)}>{hybridData.mode}</Badge>
                      </div>
                      <p className="text-xs text-[#58635B] mt-1">{hybridData.reason}</p>
                    </div>
                  </div>
                  <div className="text-right">
                    <p className="text-[11px] text-[#58635B]">Peer Agreement</p>
                    <p className="text-xs font-semibold text-[#1D4734] flex items-center justify-end gap-1 mt-0.5">
                      <CheckCircle2 className="h-3.5 w-3.5" />
                      {hybridData.peer_keys_match ? 'Master == Slave HKDF Key' : 'Verification Pending'}
                    </p>
                  </div>
                </div>

                <div className="grid grid-cols-1 sm:grid-cols-3 gap-3">
                  <div className="rounded-xl bg-[#F7F8F5] border border-[#DCE3DA] p-3">
                    <p className="text-[11px] text-[#58635B] flex items-center gap-1">
                      <KeyRound className="h-3 w-3" /> Derived Key ID &amp; Fingerprint
                    </p>
                    <p className="text-xs font-mono font-semibold text-[#1D4734] mt-1 break-all">
                      {hybridData.derived_key_id}
                    </p>
                    <p className="text-[11px] font-mono text-[#58635B] mt-0.5 break-all">
                      SHA-256: {hybridData.derived_key_fingerprint}
                    </p>
                  </div>
                  <div className="rounded-xl bg-[#F7F8F5] border border-[#DCE3DA] p-3">
                    <p className="text-[11px] text-[#58635B] flex items-center gap-1">
                      <Cpu className="h-3 w-3" /> ML-KEM-768 PQC Session
                    </p>
                    <p className="text-xs font-mono font-semibold text-[#111613] mt-1 break-all">
                      {hybridData.pqc_session_id}
                    </p>
                    <p className="text-[11px] text-[#58635B] mt-0.5">
                      QBER: {hybridData.qber_percent !== null ? `${hybridData.qber_percent.toFixed(2)}%` : 'N/A'}
                    </p>
                  </div>
                  <div className="rounded-xl bg-[#F7F8F5] border border-[#DCE3DA] p-3">
                    <p className="text-[11px] text-[#58635B]">KME Pool Consumption</p>
                    <p className="font-display text-base font-semibold text-[#111613] mt-1">
                      {hybridData.kme_pool_before} &rarr; {hybridData.kme_pool_after} keys
                    </p>
                    <p className="text-[11px] text-[#58635B] mt-0.5">
                      {hybridData.kme_pool_after < hybridData.kme_pool_before
                        ? 'Consumed 1 paired QKD key (burned after use)'
                        : 'Preserved QKD pool (PQC served session)'}
                    </p>
                  </div>
                </div>

                <div>
                  <h3 className="text-xs font-semibold uppercase tracking-wider text-[#58635B] mb-2">
                    ETSI GS QKD 014 &amp; Hybrid Key Derivation Trace
                  </h3>
                  <div className="space-y-2">
                    {hybridData.etsi_kme_trace.map((step, idx) => (
                      <div
                        key={`${step.step}-${idx}`}
                        className="flex flex-wrap items-center justify-between gap-2 rounded-xl bg-[#F7F8F5] border border-[#DCE3DA] px-3.5 py-2.5 text-xs"
                      >
                        <div className="flex items-center gap-2">
                          <Badge tone={step.status_code >= 200 && step.status_code < 300 ? 'emerald' : 'amber'}>
                            {step.status_code}
                          </Badge>
                          <span className="font-semibold text-[#111613]">{step.step}</span>
                          <span className="font-mono text-[#1D4734]">
                            {step.method} {step.path}
                          </span>
                        </div>
                        <span className="text-[#58635B]">{step.detail}</span>
                      </div>
                    ))}
                  </div>
                </div>
              </div>
            )}
          </div>
        </div>
      </Card>
    </div>
  );
};
