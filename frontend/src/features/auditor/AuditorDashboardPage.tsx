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
import { Activity, KeyRound, ShieldAlert, ShieldCheck, Wifi, WifiOff } from 'lucide-react';
import { apiClient } from '../../services/api';
import { QVaultWebSocketClient } from '../../services/websocket';
import type { PQCStatus, SecurityDashboardSummary } from '../../types';
import { Badge, Card, CardHeader, Spinner } from '../../components/ui/primitives';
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
          <h1 className="text-2xl font-bold text-white">Security Auditor Console</h1>
          <p className="text-xs text-slate-400 mt-1">
            Real-time cryptographic telemetry, replay/tamper rejections, and key lifecycle oversight.
          </p>
        </div>
        <Badge tone={wsLive ? 'emerald' : 'amber'}>
          {wsLive ? <Wifi className="h-3.5 w-3.5" /> : <WifiOff className="h-3.5 w-3.5" />}
          {wsLive ? 'Security Stream Live' : 'Stream Reconnecting'}
        </Badge>
      </div>

      {/* KPI Grid */}
      <div className="grid grid-cols-2 lg:grid-cols-4 gap-4">
        <Card className="p-4">
          <div className="text-xs text-slate-400">Total Security Events</div>
          <div className="mt-1.5 text-2xl font-bold text-white">{data.total_security_events}</div>
        </Card>
        <Card className="p-4">
          <div className="text-xs text-slate-400">Failed Auth Attempts</div>
          <div className="mt-1.5 text-2xl font-bold text-amber-300">{data.failed_auth_attempts}</div>
        </Card>
        <Card className="p-4">
          <div className="text-xs text-slate-400">Replay / Tamper Rejections</div>
          <div className="mt-1.5 text-2xl font-bold text-rose-300">
            {data.replay_attempts + data.tampered_packets}
          </div>
          <div className="text-[11px] text-slate-500 mt-0.5">
            Replay: {data.replay_attempts} · Tamper: {data.tampered_packets}
          </div>
        </Card>
        <Card className="p-4">
          <div className="text-xs text-slate-400">Active Crypto Sessions</div>
          <div className="mt-1.5 text-2xl font-bold text-emerald-300">
            {data.active_crypto_sessions}
          </div>
          <div className="text-[11px] text-slate-500 mt-0.5">
            HNDL Captures: {data.captured_hndl_packets}
          </div>
        </Card>
      </div>

      {/* Chart + Supported Algorithms & Key Rotations */}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        <Card className="lg:col-span-2">
          <CardHeader
            title="Security Events Distribution"
            subtitle="Live counts grouped by security event classification"
            action={<Activity className="h-4 w-4 text-blue-400" />}
          />
          <div className="p-5 h-72">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={data.events_by_type}>
                <CartesianGrid strokeDasharray="3 3" stroke="#1e293b" />
                <XAxis
                  dataKey="event_type"
                  tick={{ fill: '#94a3b8', fontSize: 10 }}
                  interval={0}
                  angle={-12}
                  textAnchor="end"
                  height={56}
                />
                <YAxis tick={{ fill: '#94a3b8', fontSize: 11 }} allowDecimals={false} />
                <Tooltip
                  contentStyle={{
                    backgroundColor: '#0f172a',
                    borderColor: '#334155',
                    borderRadius: 8,
                    fontSize: 12,
                  }}
                />
                <Bar dataKey="count" fill="#3b82f6" radius={[4, 4, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </Card>

        <Card>
          <CardHeader
            title="Algorithms &amp; Key Rotations"
            action={<KeyRound className="h-4 w-4 text-emerald-400" />}
          />
          <div className="p-5 space-y-4">
            <div className="space-y-1.5">
              <div className="text-xs font-semibold text-slate-300">Active Cryptographic Suite</div>
              {data.supported_algorithms.map((alg) => (
                <div key={alg} className="text-xs font-mono text-emerald-300 flex items-center gap-1.5">
                  <ShieldCheck className="h-3.5 w-3.5 shrink-0" />
                  <span className="truncate">{alg}</span>
                </div>
              ))}
            </div>
            <div className="border-t border-slate-800 pt-3">
              <div className="text-xs font-semibold text-slate-300 mb-2">
                Recent Identity Key Lifecycle
              </div>
              <div className="space-y-2">
                {pqcQuery.data?.recent_rotations.slice(0, 3).map((k) => (
                  <div
                    key={k.key_id}
                    className="rounded-lg bg-slate-950/70 border border-slate-800 p-2.5 text-[11px]"
                  >
                    <div className="flex items-center justify-between">
                      <span className="font-mono text-slate-200">{k.key_id}</span>
                      <Badge tone={k.status === 'ACTIVE' ? 'emerald' : 'slate'}>{k.status}</Badge>
                    </div>
                    <div className="text-slate-500 mt-0.5">{formatDateTime(k.created_at)}</div>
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
          title="Recent Security Incidents &amp; Simulations"
          action={<ShieldAlert className="h-4 w-4 text-rose-400" />}
        />
        <div className="p-5 overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead className="border-b border-slate-800 text-slate-400 uppercase">
              <tr>
                <th className="py-2 pr-3">Timestamp</th>
                <th className="py-2 pr-3">Severity</th>
                <th className="py-2 pr-3">Type</th>
                <th className="py-2 pr-3">Mode</th>
                <th className="py-2">Description</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-800/70">
              {data.recent_events.map((ev) => (
                <tr key={ev.id}>
                  <td className="py-2.5 pr-3 text-slate-400 whitespace-nowrap">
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
                  <td className="py-2.5 pr-3 font-mono text-slate-200">{ev.event_type}</td>
                  <td className="py-2.5 pr-3">
                    <Badge tone={ev.is_simulation ? 'amber' : 'slate'}>
                      {ev.is_simulation ? 'SIMULATION' : 'LIVE'}
                    </Badge>
                  </td>
                  <td className="py-2.5 text-slate-300">{ev.description}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </Card>
    </div>
  );
};
