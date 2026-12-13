import React, { useEffect, useState } from 'react';
import { useQuery, useQueryClient } from '@tanstack/react-query';
import {
  Bar,
  BarChart,
  CartesianGrid,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import { Activity, Cpu, KeyRound, Lock, ShieldAlert, ShieldCheck, Wifi, WifiOff } from 'lucide-react';
import { apiClient } from '../../services/api';
import { QVaultWebSocketClient } from '../../services/websocket';
import type { PQCStatus, SecurityDashboardSummary } from '../../types';
import { Badge, Card, CardHeader, Spinner, StatTile } from '../../components/ui/primitives';
import { formatDateTime } from '../../utils/format';

export const AuditorDashboardPage: React.FC = () => {
  const queryClient = useQueryClient();
  const [wsLive, setWsLive] = useState(false);

  const summaryQuery = useQuery({
    queryKey: ['security-summary'],
    queryFn: async () =>
      (await apiClient.get<SecurityDashboardSummary>('/security/summary')).data,
  });

  const pqcQuery = useQuery({
    queryKey: ['pqc-status'],
    queryFn: async () => (await apiClient.get<PQCStatus>('/pqc/status')).data,
  });

  useEffect(() => {
    const ws = new QVaultWebSocketClient(
      '/ws/security',
      (msg) => {
        if (msg.type === 'SECURITY_EVENT') {
          void queryClient.invalidateQueries({ queryKey: ['security-summary'] });
          void queryClient.invalidateQueries({ queryKey: ['security-events'] });
        }
      },
      setWsLive,
    );
    ws.connect();
    return () => ws.disconnect();
  }, [queryClient]);

  if (summaryQuery.isLoading) return <Spinner label="Loading security telemetry..." />;
  const data = summaryQuery.data;
  if (!data) return null;

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="font-display text-2xl font-bold text-[#111613]">
            Security Auditor Console
          </h1>
          <p className="text-xs text-[#58635B] mt-1">
            Real-time cryptographic telemetry, replay/tamper rejections, and key lifecycle oversight.
          </p>
        </div>
        <Badge tone={wsLive ? 'emerald' : 'amber'}>
          {wsLive ? <Wifi className="h-3.5 w-3.5" /> : <WifiOff className="h-3.5 w-3.5" />}
          {wsLive ? 'Security Stream Live' : 'Stream Reconnecting'}
        </Badge>
      </div>

      {/* Rentify-style 4-Tone Pastel KPI Tiles */}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
        <StatTile
          tone="sand"
          tag="TELEMETRY"
          label="Total Security Events"
          value={data.total_security_events}
          sublabel="Persisted audit & threat records"
          icon={<Activity className="h-4 w-4" />}
        />
        <StatTile
          tone="copper"
          tag="AUTH"
          label="Failed Auth Attempts"
          value={data.failed_auth_attempts}
          sublabel="Blocked login & token anomalies"
          icon={<Lock className="h-4 w-4" />}
        />
        <StatTile
          tone="rose"
          tag={`Replay ${data.replay_attempts} · Tamper ${data.tampered_packets}`}
          label="Replay / Tamper Rejections"
          value={data.replay_attempts + data.tampered_packets}
          sublabel="AEAD & nonce defenses triggered"
          icon={<ShieldAlert className="h-4 w-4" />}
        />
        <StatTile
          tone="teal"
          tag={`HNDL: ${data.captured_hndl_packets}`}
          label="Active Crypto Sessions"
          value={data.active_crypto_sessions}
          sublabel="Authenticated ML-KEM sessions"
          icon={<Cpu className="h-4 w-4" />}
        />
      </div>

      {/* Chart + Supported Algorithms & Key Rotations */}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        <Card className="lg:col-span-2">
          <CardHeader
            title="Security Events Distribution"
            subtitle="Live counts grouped by security event classification"
            action={<Activity className="h-4 w-4 text-[#1D4734]" />}
          />
          <div className="p-5 h-72">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={data.events_by_type}>
                <CartesianGrid strokeDasharray="3 3" stroke="#E2E8E0" />
                <XAxis
                  dataKey="event_type"
                  tick={{ fill: '#58635B', fontSize: 10 }}
                  interval={0}
                  angle={-12}
                  textAnchor="end"
                  height={56}
                />
                <YAxis tick={{ fill: '#58635B', fontSize: 11 }} allowDecimals={false} />
                <Tooltip
                  contentStyle={{
                    backgroundColor: '#FFFFFF',
                    borderColor: '#CFD7CE',
                    borderRadius: 12,
                    fontSize: 12,
                    color: '#111613',
                  }}
                />
                <Bar dataKey="count" fill="#1D4734" radius={[6, 6, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </Card>

        <Card>
          <CardHeader
            title="Algorithms & Key Rotations"
            action={<KeyRound className="h-4 w-4 text-[#1D4734]" />}
          />
          <div className="p-5 space-y-4">
            <div className="space-y-1.5">
              <div className="text-xs font-semibold text-[#111613]">Active Cryptographic Suite</div>
              {data.supported_algorithms.map((alg) => (
                <div key={alg} className="text-xs font-mono font-medium text-[#1D4734] flex items-center gap-1.5">
                  <ShieldCheck className="h-3.5 w-3.5 shrink-0" />
                  <span className="truncate">{alg}</span>
                </div>
              ))}
            </div>
            <div className="border-t border-[#E5EAE3] pt-3">
              <div className="text-xs font-semibold text-[#111613] mb-2">
                Recent Identity Key Lifecycle
              </div>
              <div className="space-y-2">
                {pqcQuery.data?.recent_rotations.slice(0, 3).map((k) => (
                  <div
                    key={k.key_id}
                    className="rounded-xl bg-[#F7F8F5] border border-[#DCE3DA] p-2.5 text-[11px]"
                  >
                    <div className="flex items-center justify-between gap-2">
                      <span className="font-mono font-medium text-[#111613] truncate">{k.key_id}</span>
                      <Badge tone={k.status === 'ACTIVE' ? 'emerald' : 'slate'}>{k.status}</Badge>
                    </div>
                    <div className="text-[#58635B] mt-0.5">{formatDateTime(k.created_at)}</div>
                  </div>
                ))}
              </div>
            </div>
          </div>
        </Card>
      </div>

      {/* Recent Incidents */}
      <Card>
        <CardHeader
          title="Recent Security Incidents & Simulations"
          action={<ShieldAlert className="h-4 w-4 text-[#B91C1C]" />}
        />
        <div className="p-5 overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead className="border-b border-[#E5EAE3] text-[#58635B] uppercase">
              <tr>
                <th className="py-2.5 pr-3">Timestamp</th>
                <th className="py-2.5 pr-3">Severity</th>
                <th className="py-2.5 pr-3">Type</th>
                <th className="py-2.5 pr-3">Mode</th>
                <th className="py-2.5">Description</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-[#EEF2ED]">
              {data.recent_events.map((ev) => (
                <tr key={ev.id} className="hover:bg-[#F7F8F5]">
                  <td className="py-2.5 pr-3 text-[#58635B] whitespace-nowrap">
                    {formatDateTime(ev.created_at)}
                  </td>
                  <td className="py-2.5 pr-3">
                    <Badge
                      tone={
                        ev.severity === 'HIGH' || ev.severity === 'CRITICAL'
                          ? 'rose'
                          : ev.severity === 'MEDIUM'
                            ? 'amber'
                            : 'blue'
                      }
                    >
                      {ev.severity}
                    </Badge>
                  </td>
                  <td className="py-2.5 pr-3 font-mono font-medium text-[#111613]">{ev.event_type}</td>
                  <td className="py-2.5 pr-3">
                    <Badge tone={ev.is_simulation ? 'amber' : 'slate'}>
                      {ev.is_simulation ? 'SIMULATION' : 'LIVE'}
                    </Badge>
                  </td>
                  <td className="py-2.5 text-[#2F3A33]">{ev.description}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </Card>
    </div>
  );
};
