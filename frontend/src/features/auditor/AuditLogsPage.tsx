import React, { useState } from 'react';
import { useQuery } from '@tanstack/react-query';
import { CheckCircle2, FileText, ShieldAlert } from 'lucide-react';
import { apiClient } from '../../services/api';
import type { PaginatedAuditLogs } from '../../types';
import { AlertBanner, Badge, Button, Card, CardHeader, Spinner } from '../../components/ui/primitives';
import { formatDateTime } from '../../utils/format';

export const AuditLogsPage: React.FC = () => {
  const [page, setPage] = useState(1);

  const auditQuery = useQuery({
    queryKey: ['audit-logs', page],
    queryFn: async () =>
      (await apiClient.get<PaginatedAuditLogs>(`/security/audit-logs?page=${page}&page_size=20`)).data,
  });

  if (auditQuery.isLoading) return <Spinner label="Verifying audit hash-chain..." />;
  const data = auditQuery.data;
  if (!data) return null;

  return (
    <div className="space-y-6">
      <div>
        <h1 className="font-display text-2xl font-bold text-[#111613]">
          Tamper-Evident Audit Trail
        </h1>
        <p className="text-xs text-[#58635B] mt-1">
          Append-only SHA-256 hash-chained records with secret redaction.
        </p>
      </div>

      <AlertBanner
        tone={data.chain_verification.valid ? 'success' : 'error'}
        title={
          data.chain_verification.valid
            ? `Hash-Chain Integrity Verified (${data.chain_verification.checked_entries} entries)`
            : `Hash-Chain Break Detected at Sequence #${data.chain_verification.broken_at_sequence}`
        }
        message={`Checkpoint Hash: ${data.chain_verification.checkpoint_hash} — ${data.chain_verification.limitation_note}`}
      />

      <Card>
        <CardHeader
          title="Audit Log Entries"
          action={
            <div className="flex items-center gap-2 text-xs text-[#2F3A33]">
              {data.chain_verification.valid ? (
                <CheckCircle2 className="h-4 w-4 text-[#1D4734]" />
              ) : (
                <ShieldAlert className="h-4 w-4 text-[#B91C1C]" />
              )}
              <FileText className="h-4 w-4 text-[#58635B]" />
            </div>
          }
        />
        <div className="p-5 overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead className="border-b border-[#E5EAE3] text-[#58635B] uppercase">
              <tr>
                <th className="py-2.5 pr-3">Seq</th>
                <th className="py-2.5 pr-3">Timestamp</th>
                <th className="py-2.5 pr-3">Action</th>
                <th className="py-2.5 pr-3">Resource</th>
                <th className="py-2.5 pr-3">Outcome</th>
                <th className="py-2.5">Entry Hash (SHA-256)</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-[#EEF2ED]">
              {data.items.map((row) => (
                <tr key={row.id} className="hover:bg-[#F7F8F5]">
                  <td className="py-2.5 pr-3 font-mono text-[#58635B]">#{row.sequence_number}</td>
                  <td className="py-2.5 pr-3 text-[#58635B] whitespace-nowrap">
                    {formatDateTime(row.timestamp)}
                  </td>
                  <td className="py-2.5 pr-3 font-mono font-medium text-[#111613]">{row.action}</td>
                  <td className="py-2.5 pr-3 text-[#2F3A33]">
                    {row.resource_type} {row.resource_id ? `(${row.resource_id.slice(0, 8)}…)` : ''}
                  </td>
                  <td className="py-2.5 pr-3">
                    <Badge tone={row.outcome === 'SUCCESS' ? 'emerald' : 'rose'}>
                      {row.outcome}
                    </Badge>
                  </td>
                  <td className="py-2.5 font-mono text-[#58635B]">
                    {row.entry_hash.slice(0, 18)}…
                  </td>
                </tr>
              ))}
            </tbody>
          </table>

          <div className="mt-4 flex items-center justify-between text-xs text-[#58635B]">
            <span>
              Page {data.page} · Total {data.total} audit records
            </span>
            <div className="flex gap-2">
              <Button
                variant="secondary"
                className="py-1 px-3 text-xs"
                disabled={page <= 1}
                onClick={() => setPage((p) => Math.max(1, p - 1))}
              >
                Previous
              </Button>
              <Button
                variant="secondary"
                className="py-1 px-3 text-xs"
                disabled={page * data.page_size >= data.total}
                onClick={() => setPage((p) => p + 1)}
              >
                Next
              </Button>
            </div>
          </div>
        </div>
      </Card>
    </div>
  );
};
