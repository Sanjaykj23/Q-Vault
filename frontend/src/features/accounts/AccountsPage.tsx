import React, { useState } from 'react';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { Eye, EyeOff, Plus, Wallet } from 'lucide-react';
import { apiClient } from '../../services/api';
import type { Account } from '../../types';
import {
  AlertBanner,
  Badge,
  Button,
  Card,
  CardHeader,
  Spinner,
} from '../../components/ui/primitives';
import { extractApiErrorMessage, formatDateTime, formatINRFromPaise } from '../../utils/format';

export const AccountsPage: React.FC = () => {
  const queryClient = useQueryClient();
  const [revealedIds, setRevealedIds] = useState<Record<string, boolean>>({});
  const [newType, setNewType] = useState<'SAVINGS' | 'CURRENT'>('CURRENT');
  const [errorMsg, setErrorMsg] = useState<string | null>(null);

  const accountsQuery = useQuery({
    queryKey: ['accounts'],
    queryFn: async () => (await apiClient.get<Account[]>('/accounts')).data,
  });

  const openMutation = useMutation({
    mutationFn: async () =>
      (await apiClient.post<Account>('/accounts', { account_type: newType })).data,
    onSuccess: () => {
      setErrorMsg(null);
      void queryClient.invalidateQueries({ queryKey: ['accounts'] });
      void queryClient.invalidateQueries({ queryKey: ['accounts-summary'] });
    },
    onError: (err) => setErrorMsg(extractApiErrorMessage(err)),
  });

  if (accountsQuery.isLoading) return <Spinner label="Loading accounts..." />;

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-white">Your Q-Vault Accounts</h1>
          <p className="text-xs text-slate-400 mt-1">
            Account numbers are masked by default; balances are stored in integer INR paise.
          </p>
        </div>

        <div className="flex items-center gap-2">
          <select
            value={newType}
            onChange={(e) => setNewType(e.target.value as 'SAVINGS' | 'CURRENT')}
            className="rounded-lg border border-slate-700 bg-slate-900 px-3 py-2 text-xs text-white"
          >
            <option value="CURRENT">CURRENT Account</option>
            <option value="SAVINGS">SAVINGS Account</option>
          </select>
          <Button onClick={() => openMutation.mutate()} loading={openMutation.isPending}>
            <Plus className="h-4 w-4" />
            Open Account
          </Button>
        </div>
      </div>

      {errorMsg && <AlertBanner tone="error" message={errorMsg} />}

      <div className="grid grid-cols-1 md:grid-cols-2 gap-5">
        {accountsQuery.data?.map((acct) => {
          const isRevealed = Boolean(revealedIds[acct.id]);
          return (
            <Card key={acct.id} className="overflow-hidden">
              <CardHeader
                title={`${acct.account_type} Account`}
                subtitle={`Opened ${formatDateTime(acct.created_at)}`}
                action={
                  <Badge tone={acct.status === 'ACTIVE' ? 'emerald' : 'amber'}>{acct.status}</Badge>
                }
              />
              <div className="p-5 space-y-4">
                <div className="flex items-center justify-between">
                  <div>
                    <div className="text-xs text-slate-400">Available Ledger Balance</div>
                    <div className="text-2xl font-bold text-white mt-1">
                      {formatINRFromPaise(acct.balance_paise)}
                    </div>
                  </div>
                  <Wallet className="h-7 w-7 text-blue-400/70" />
                </div>

                <div className="flex items-center justify-between rounded-lg bg-slate-950/70 border border-slate-800 px-3.5 py-2.5">
                  <div>
                    <div className="text-[11px] text-slate-400">Account Number ({acct.currency})</div>
                    <div className="font-mono text-sm text-slate-100">
                      {isRevealed ? acct.account_number : acct.masked_account_number}
                    </div>
                  </div>
                  <button
                    type="button"
                    onClick={() =>
                      setRevealedIds((prev) => ({ ...prev, [acct.id]: !prev[acct.id] }))
                    }
                    className="inline-flex items-center gap-1.5 text-xs text-blue-400 hover:text-blue-300 cursor-pointer"
                  >
                    {isRevealed ? <EyeOff className="h-4 w-4" /> : <Eye className="h-4 w-4" />}
                    {isRevealed ? 'Mask' : 'Reveal'}
                  </button>
                </div>
              </div>
            </Card>
          );
        })}
      </div>
    </div>
  );
};
