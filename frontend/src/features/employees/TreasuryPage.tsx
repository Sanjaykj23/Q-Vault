import React from 'react';
import { useQuery } from '@tanstack/react-query';
import { Landmark } from 'lucide-react';
import { apiClient } from '../../services/api';
import { Badge, Card, CardHeader, Spinner } from '../../components/ui/primitives';
import { formatDateTime, formatINRFromPaise } from '../../utils/format';

interface TreasuryOverview {
  total_system_liquidity_paise: number;
  currency: string;
  active_accounts: number;
  recent_settlements: Array<{
    reference_id: string;
    amount_paise: number;
    status: string;
    sender_masked: string;
    receiver_masked: string;
    created_at: string;
  }>;
}

export const TreasuryPage: React.FC = () => {
  const query = useQuery({
    queryKey: ['treasury-overview'],
    queryFn: async () =>
      (await apiClient.get<TreasuryOverview>('/employees/treasury/overview')).data,
  });

  if (query.isLoading) return <Spinner label="Loading treasury ledger..." />;
  const data = query.data;
  if (!data) return null;

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-white">Interbank Treasury Desk</h1>
        <p className="text-xs text-slate-400 mt-1">
          Masked institutional liquidity oversight and settlement telemetry.
        </p>
      </div>

      <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
        <Card className="p-5">
          <div className="flex items-center justify-between text-xs text-slate-400">
            <span>Total Platform Liquidity</span>
            <Landmark className="h-4 w-4 text-emerald-400" />
          </div>
          <div className="mt-2 text-2xl font-bold text-white">
            {formatINRFromPaise(data.total_system_liquidity_paise)}
          </div>
        </Card>
        <Card className="p-5">
          <div className="text-xs text-slate-400">Active Custodial Accounts</div>
          <div className="mt-2 text-2xl font-bold text-white">{data.active_accounts}</div>
        </Card>
      </div>

      <Card>
        <CardHeader title="Recent Settlement Activity (Masked)" />
        <div className="p-5 overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead className="border-b border-slate-800 text-slate-400 uppercase">
              <tr>
                <th className="py-2 pr-3">Reference</th>
                <th className="py-2 pr-3">Sender</th>
                <th className="py-2 pr-3">Receiver</th>
                <th className="py-2 pr-3">Status</th>
                <th className="py-2 pr-3">Timestamp</th>
                <th className="py-2 text-right">Amount</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-800/70">
              {data.recent_settlements.map((s) => (
                <tr key={s.reference_id}>
                  <td className="py-2.5 pr-3 font-mono text-slate-200">{s.reference_id}</td>
                  <td className="py-2.5 pr-3 font-mono text-slate-400">{s.sender_masked}</td>
                  <td className="py-2.5 pr-3 font-mono text-slate-400">{s.receiver_masked}</td>
                  <td className="py-2.5 pr-3">
                    <Badge tone={s.status === 'COMPLETED' ? 'emerald' : 'amber'}>{s.status}</Badge>
                  </td>
                  <td className="py-2.5 pr-3 text-slate-400">{formatDateTime(s.created_at)}</td>
                  <td className="py-2.5 text-right font-semibold text-white">
                    {formatINRFromPaise(s.amount_paise)}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </Card>
    </div>
  );
};
