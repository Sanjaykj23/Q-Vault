import React, { useState } from 'react';
import { useQuery } from '@tanstack/react-query';
import { Search } from 'lucide-react';
import { apiClient } from '../../services/api';
import type { PaginatedTransactions } from '../../types';
import { Badge, Button, Card, CardHeader, EmptyState, Spinner } from '../../components/ui/primitives';
import { formatDateTime, formatINRFromPaise } from '../../utils/format';

export const TransactionsPage: React.FC = () => {
  const [page, setPage] = useState(1);
  const [direction, setDirection] = useState<string>('');
  const [referenceSearch, setReferenceSearch] = useState('');

  const txQuery = useQuery({
    queryKey: ['transactions-list', page, direction, referenceSearch],
    queryFn: async () => {
      const params = new URLSearchParams({
        page: String(page),
        page_size: '15',
      });
      if (direction) params.set('direction', direction);
      if (referenceSearch.trim()) params.set('reference_id', referenceSearch.trim());
      return (await apiClient.get<PaginatedTransactions>(`/payments/history?${params.toString()}`)).data;
    },
  });

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-white">Transaction History &amp; Ledger</h1>
        <p className="text-xs text-slate-400 mt-1">
          Searchable, paginated double-entry transaction log scoped to your owned accounts.
        </p>
      </div>

      <Card>
        <CardHeader
          title="Filter Transactions"
          action={
            <div className="flex flex-wrap items-center gap-2">
              <div className="relative">
                <Search className="h-3.5 w-3.5 text-slate-400 absolute left-3 top-2.5" />
                <input
                  type="text"
                  value={referenceSearch}
                  onChange={(e) => {
                    setReferenceSearch(e.target.value);
                    setPage(1);
                  }}
                  placeholder="Reference ID..."
                  className="rounded-lg border border-slate-700 bg-slate-950 pl-8 pr-3 py-1.5 text-xs text-white"
                />
              </div>
              <select
                value={direction}
                onChange={(e) => {
                  setDirection(e.target.value);
                  setPage(1);
                }}
                className="rounded-lg border border-slate-700 bg-slate-950 px-3 py-1.5 text-xs text-white"
              >
                <option value="">All Directions</option>
                <option value="DEBIT">DEBIT (Outbound)</option>
                <option value="CREDIT">CREDIT (Inbound)</option>
              </select>
            </div>
          }
        />

        <div className="p-5 overflow-x-auto">
          {txQuery.isLoading ? (
            <Spinner label="Fetching ledger..." />
          ) : !txQuery.data?.items.length ? (
            <EmptyState
              title="No matching transactions"
              description="Adjust your search filter or initiate a transfer to populate the ledger."
            />
          ) : (
            <>
              <table className="w-full text-left text-xs">
                <thead className="border-b border-slate-800 text-slate-400 uppercase">
                  <tr>
                    <th className="py-2.5 pr-3">Date</th>
                    <th className="py-2.5 pr-3">Reference</th>
                    <th className="py-2.5 pr-3">Description</th>
                    <th className="py-2.5 pr-3">Counterparty</th>
                    <th className="py-2.5 pr-3">Direction</th>
                    <th className="py-2.5 pr-3">Status</th>
                    <th className="py-2.5 text-right">Amount</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-800/70">
                  {txQuery.data.items.map((tx) => (
                    <tr key={tx.id} className="hover:bg-slate-800/30">
                      <td className="py-3 pr-3 text-slate-300 whitespace-nowrap">
                        {formatDateTime(tx.created_at)}
                      </td>
                      <td className="py-3 pr-3 font-mono text-slate-200">{tx.reference_id}</td>
                      <td className="py-3 pr-3 text-slate-200">
                        {tx.description || tx.transaction_type}
                      </td>
                      <td className="py-3 pr-3 font-mono text-slate-400">
                        {tx.direction === 'CREDIT'
                          ? tx.sender_masked_account ?? 'SYSTEM'
                          : tx.receiver_masked_account}
                      </td>
                      <td className="py-3 pr-3">
                        <Badge tone={tx.direction === 'CREDIT' ? 'emerald' : 'slate'}>
                          {tx.direction}
                        </Badge>
                      </td>
                      <td className="py-3 pr-3">
                        <Badge tone={tx.status === 'COMPLETED' ? 'emerald' : 'amber'}>
                          {tx.status}
                        </Badge>
                      </td>
                      <td
                        className={`py-3 text-right font-semibold whitespace-nowrap ${
                          tx.direction === 'CREDIT' ? 'text-emerald-400' : 'text-slate-100'
                        }`}
                      >
                        {tx.direction === 'CREDIT' ? '+' : '-'}
                        {formatINRFromPaise(tx.amount_paise)}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>

              <div className="mt-4 flex items-center justify-between text-xs text-slate-400">
                <span>
                  Page {txQuery.data.page} · Total {txQuery.data.total} record(s)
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
                    disabled={page * txQuery.data.page_size >= txQuery.data.total}
                    onClick={() => setPage((p) => p + 1)}
                  >
                    Next
                  </Button>
                </div>
              </div>
            </>
          )}
        </div>
      </Card>
    </div>
  );
};
