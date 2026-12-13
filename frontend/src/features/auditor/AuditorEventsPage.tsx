import React, { useState } from 'react';
import { useQuery } from '@tanstack/react-query';
import { apiClient } from '../../services/api';
import type { SecurityEventItem } from '../../types';
import { Badge, Card, CardHeader, EmptyState, Spinner } from '../../components/ui/primitives';
import { formatDateTime } from '../../utils/format';

export const AuditorEventsPage: React.FC = () => {
  const [filterType, setFilterType] = useState('');

  const eventsQuery = useQuery({
    queryKey: ['security-events', filterType],
    queryFn: async () => {
      const qs = filterType ? `?event_type=${encodeURIComponent(filterType)}` : '';
      return (await apiClient.get<SecurityEventItem[]>(`/security/events${qs}`)).data;
    },
  });

  return (
    <div className="space-y-6">
      <div>
        <h1 className="font-display text-2xl font-bold text-[#111613]">Security Events Log</h1>
        <p className="text-xs text-[#58635B] mt-1">
          Detailed stream of authentication anomalies, replay/tamper rejections, and simulations.
        </p>
      </div>

      <Card>
        <CardHeader
          title="Recorded Security Events"
          action={
            <select
              value={filterType}
              onChange={(e) => setFilterType(e.target.value)}
              className="qv-input w-auto py-1.5 text-xs"
            >
              <option value="">All Event Types</option>
              <option value="FAILED_AUTHENTICATION">FAILED_AUTHENTICATION</option>
              <option value="REFRESH_TOKEN_REUSE">REFRESH_TOKEN_REUSE</option>
              <option value="PACKET_INTERCEPTION_SIMULATION">PACKET_INTERCEPTION_SIMULATION</option>
              <option value="REPLAY_ATTACK_SIMULATION">REPLAY_ATTACK_SIMULATION</option>
              <option value="CIPHERTEXT_TAMPERING_SIMULATION">CIPHERTEXT_TAMPERING_SIMULATION</option>
              <option value="MITM_KEY_SUBSTITUTION_SIMULATION">MITM_KEY_SUBSTITUTION_SIMULATION</option>
            </select>
          }
        />
        <div className="p-5">
          {eventsQuery.isLoading ? (
            <Spinner label="Loading security events..." />
          ) : !eventsQuery.data?.length ? (
            <EmptyState
              title="No security events found"
              description="Run an attack simulation or wait for live security events."
            />
          ) : (
            <div className="space-y-3">
              {eventsQuery.data.map((ev) => (
                <div
                  key={ev.id}
                  className="rounded-xl border border-[#DCE3DA] bg-[#F7F8F5] p-4 flex flex-wrap items-start justify-between gap-3"
                >
                  <div className="space-y-1">
                    <div className="flex flex-wrap items-center gap-2">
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
                      <span className="font-display text-sm font-semibold text-[#111613]">
                        {ev.title}
                      </span>
                      <Badge tone={ev.is_simulation ? 'amber' : 'emerald'}>
                        {ev.is_simulation ? 'SIMULATION' : 'PRODUCTION_EVENT'}
                      </Badge>
                    </div>
                    <p className="text-xs text-[#2F3A33]">{ev.description}</p>
                    <div className="text-[11px] font-mono text-[#58635B]">
                      {ev.event_type} · IP: {ev.source_ip ?? 'n/a'} · {formatDateTime(ev.created_at)}
                    </div>
                  </div>
                </div>
              ))}
            </div>
          )}
        </div>
      </Card>
    </div>
  );
};
