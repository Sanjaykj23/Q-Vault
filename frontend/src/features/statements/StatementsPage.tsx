import React, { useState } from 'react';
import { useQuery } from '@tanstack/react-query';
import { FileDown, FileSpreadsheet } from 'lucide-react';
import { apiClient } from '../../services/api';
import type { Account, StatementData } from '../../types';
import { Button, Card, CardHeader, Spinner } from '../../components/ui/primitives';
import { formatDateTime, formatINRFromPaise } from '../../utils/format';

export const StatementsPage: React.FC = () => {
  const [selectedAccountId, setSelectedAccountId] = useState<string>('');

  const accountsQuery = useQuery({
    queryKey: ['accounts'],
    queryFn: async () => (await apiClient.get<Account[]>('/accounts')).data,
  });

  const activeAccountId = selectedAccountId || accountsQuery.data?.[0]?.id || '';

  const statementQuery = useQuery({
    queryKey: ['statement-preview', activeAccountId],
    enabled: Boolean(activeAccountId),
    queryFn: async () =>
      (await apiClient.get<StatementData>(`/accounts/${activeAccountId}/statement?format=json`)).data,
  });

  const downloadFile = async (format: 'pdf' | 'csv') => {
    if (!activeAccountId) return;
    const res = await apiClient.get<Blob>(
      `/accounts/${activeAccountId}/statement?format=${format}`,
      { responseType: 'blob' },
    );
    const url = window.URL.createObjectURL(res.data);
    const a = document.createElement('a');
    a.href = url;
    a.download = `qvault-statement-${activeAccountId}.${format}`;
    a.click();
    window.URL.revokeObjectURL(url);
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="font-display text-2xl font-bold text-[#111613]">Account Statements</h1>
          <p className="text-xs text-[#58635B] mt-1">
            Generated directly from authoritative double-entry ledger records.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <select
            value={activeAccountId}
            onChange={(e) => setSelectedAccountId(e.target.value)}
            className="qv-input w-auto py-2 text-xs font-medium"
          >
            {accountsQuery.data?.map((a) => (
              <option key={a.id} value={a.id}>
                {a.account_type} ({a.masked_account_number})
              </option>
            ))}
          </select>
          <Button variant="secondary" onClick={() => void downloadFile('csv')}>
            <FileSpreadsheet className="h-4 w-4" />
            Export CSV
          </Button>
          <Button onClick={() => void downloadFile('pdf')}>
            <FileDown className="h-4 w-4" />
            Download PDF
          </Button>
        </div>
      </div>

      {statementQuery.isLoading ? (
        <Spinner label="Computing ledger statement..." />
      ) : (
        statementQuery.data && (
          <Card>
            <CardHeader
              title={`${statementQuery.data.customer_name} — ${statementQuery.data.masked_account_number}`}
              subtitle={`Opening: ${formatINRFromPaise(statementQuery.data.opening_balance_paise)} · Closing: ${formatINRFromPaise(statementQuery.data.closing_balance_paise)}`}
            />
            <div className="p-5 overflow-x-auto">
              <table className="w-full text-left text-xs">
                <thead className="border-b border-[#E5EAE3] text-[#58635B] uppercase">
                  <tr>
                    <th className="py-2.5 pr-3">Date</th>
                    <th className="py-2.5 pr-3">Reference</th>
                    <th className="py-2.5 pr-3">Description</th>
                    <th className="py-2.5 pr-3 text-right">Debit</th>
                    <th className="py-2.5 pr-3 text-right">Credit</th>
                    <th className="py-2.5 text-right">Running Balance</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-[#EEF2ED]">
                  {statementQuery.data.items.map((row, idx) => (
                    <tr key={`${row.reference_id}-${idx}`} className="hover:bg-[#F7F8F5]">
                      <td className="py-2.5 pr-3 text-[#58635B]">{formatDateTime(row.date)}</td>
                      <td className="py-2.5 pr-3 font-mono font-medium text-[#111613]">
                        {row.reference_id}
                      </td>
                      <td className="py-2.5 pr-3 text-[#111613]">{row.description}</td>
                      <td className="py-2.5 pr-3 text-right text-[#B91C1C]">
                        {row.debit_paise ? formatINRFromPaise(row.debit_paise) : '—'}
                      </td>
                      <td className="py-2.5 pr-3 text-right text-[#1D4734]">
                        {row.credit_paise ? formatINRFromPaise(row.credit_paise) : '—'}
                      </td>
                      <td className="py-2.5 text-right font-display font-semibold text-[#111613]">
                        {formatINRFromPaise(row.running_balance_paise)}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </Card>
        )
      )}
    </div>
  );
};
