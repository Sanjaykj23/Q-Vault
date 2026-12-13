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
          <h1 className="font-display text-2xl font-bold text-[#111613]">Your Q-Vault Accounts</h1>
          <p className="text-xs text-[#58635B] mt-1">
            Account numbers are masked by default; balances are stored in integer INR paise.
          </p>
        </div>

        <div className="flex items-center gap-2">
          <select
            value={newType}
            onChange={(e) => setNewType(e.target.value as 'SAVINGS' | 'CURRENT')}
            className="qv-input w-auto py-2 text-xs font-medium"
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
        {accountsQuery.data?.map((acct, index) => {
          const isRevealed = Boolean(revealedIds[acct.id]);
          const accentBg = index % 2 === 0 ? 'bg-[#D4C4BA]' : 'bg-[#849FA8]';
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
                <div className={`rounded-xl ${accentBg} p-4 flex items-center justify-between`}>
                  <div>
                    <div className="text-xs font-medium text-[#111613]/75">Available Ledger Balance</div>
                    <div className="font-display text-2xl font-bold text-[#111613] mt-1">
                      {formatINRFromPaise(acct.balance_paise)}
                    </div>
                  </div>
                  <div className="h-10 w-10 rounded-full bg-[#111613] text-white flex items-center justify-center">
                    <Wallet className="h-4 w-4" />
                  </div>
                </div>

                <div className="flex items-center justify-between rounded-xl bg-[#F7F8F5] border border-[#DCE3DA] px-4 py-3">
                  <div>
                    <div className="text-[11px] font-medium text-[#58635B]">
                      Account Number ({acct.currency})
                    </div>
                    <div className="font-mono text-sm font-semibold text-[#111613] mt-0.5">
                      {isRevealed ? acct.account_number : acct.masked_account_number}
                    </div>
                  </div>
                  <button
                    type="button"
                    onClick={() =>
                      setRevealedIds((prev) => ({ ...prev, [acct.id]: !prev[acct.id] }))
                    }
                    className="inline-flex items-center gap-1.5 rounded-lg border border-[#CFD7CE] bg-white px-2.5 py-1.5 text-xs font-semibold text-[#1D4734] hover:bg-[#E4E8E3] cursor-pointer"
                  >
                    {isRevealed ? <EyeOff className="h-3.5 w-3.5" /> : <Eye className="h-3.5 w-3.5" />}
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
