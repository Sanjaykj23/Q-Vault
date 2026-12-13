import React from 'react';
import { useQuery } from '@tanstack/react-query';
import { Landmark, ShieldCheck } from 'lucide-react';
import { apiClient } from '../../services/api';
import { Badge, Card, CardHeader, Spinner, StatTile } from '../../components/ui/primitives';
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
        <h1 className="font-display text-2xl font-bold text-[#111613]">Interbank Treasury Desk</h1>
        <p className="text-xs text-[#58635B] mt-1">
          Masked institutional liquidity oversight and settlement telemetry.
        </p>
      </div>

      <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
        <StatTile
          tone="sand"
          tag={data.currency}
          label="Total Platform Liquidity"
          value={formatINRFromPaise(data.total_system_liquidity_paise)}
          sublabel="Aggregate verified customer balances"
          icon={<Landmark className="h-4 w-4" />}
        />
        <StatTile
          tone="teal"
          tag="CUSTODIAL"
          label="Active Custodial Accounts"
          value={data.active_accounts}
          sublabel="Authoritative PostgreSQL ledger accounts"
          icon={<ShieldCheck className="h-4 w-4" />}
        />
      </div>

      <Card>
        <CardHeader title="Recent Settlement Activity (Masked)" />
        <div className="p-5 overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead className="border-b border-[#E5EAE3] text-[#58635B] uppercase">
              <tr>
                <th className="py-2.5 pr-3">Reference</th>
                <th className="py-2.5 pr-3">Sender</th>
                <th className="py-2.5 pr-3">Receiver</th>
                <th className="py-2.5 pr-3">Status</th>
                <th className="py-2.5 pr-3">Timestamp</th>
                <th className="py-2.5 text-right">Amount</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-[#EEF2ED]">
              {data.recent_settlements.map((s) => (
                <tr key={s.reference_id} className="hover:bg-[#F7F8F5]">
                  <td className="py-2.5 pr-3 font-mono font-medium text-[#111613]">
                    {s.reference_id}
                  </td>
                  <td className="py-2.5 pr-3 font-mono text-[#58635B]">{s.sender_masked}</td>
                  <td className="py-2.5 pr-3 font-mono text-[#58635B]">{s.receiver_masked}</td>
                  <td className="py-2.5 pr-3">
                    <Badge tone={s.status === 'COMPLETED' ? 'emerald' : 'amber'}>{s.status}</Badge>
                  </td>
                  <td className="py-2.5 pr-3 text-[#58635B]">{formatDateTime(s.created_at)}</td>
                  <td className="py-2.5 text-right font-display font-semibold text-[#111613]">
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
