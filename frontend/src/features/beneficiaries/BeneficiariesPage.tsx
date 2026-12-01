import React, { useState } from 'react';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { Trash2, UserPlus, Users } from 'lucide-react';
import { apiClient } from '../../services/api';
import type { Beneficiary } from '../../types';
import {
  AlertBanner,
  Button,
  Card,
  CardHeader,
  EmptyState,
  Spinner,
} from '../../components/ui/primitives';
import { extractApiErrorMessage, formatDateTime } from '../../utils/format';

export const BeneficiariesPage: React.FC = () => {
  const queryClient = useQueryClient();
  const [nickname, setNickname] = useState('');
  const [accountNumber, setAccountNumber] = useState('');
  const [errorMsg, setErrorMsg] = useState<string | null>(null);

  const listQuery = useQuery({
    queryKey: ['beneficiaries'],
    queryFn: async () => (await apiClient.get<Beneficiary[]>('/beneficiaries')).data,
  });

  const addMutation = useMutation({
    mutationFn: async () =>
      (
        await apiClient.post<Beneficiary>('/beneficiaries', {
          nickname: nickname.trim(),
          account_number: accountNumber.trim(),
        })
      ).data,
    onSuccess: () => {
      setNickname('');
      setAccountNumber('');
      setErrorMsg(null);
      void queryClient.invalidateQueries({ queryKey: ['beneficiaries'] });
    },
    onError: (err) => setErrorMsg(extractApiErrorMessage(err)),
  });

  const deleteMutation = useMutation({
    mutationFn: async (id: string) => apiClient.delete(`/beneficiaries/${id}`),
    onSuccess: () => void queryClient.invalidateQueries({ queryKey: ['beneficiaries'] }),
  });

  return (
    <div className="space-y-6 max-w-4xl">
      <div>
        <h1 className="text-2xl font-bold text-white">Verified Beneficiaries</h1>
        <p className="text-xs text-slate-400 mt-1">
          Recipient accounts are verified on addition and re-validated at transfer execution time.
        </p>
      </div>

      {errorMsg && <AlertBanner tone="error" message={errorMsg} />}

      <Card>
        <CardHeader title="Add New Beneficiary" />
        <form
          onSubmit={(e) => {
            e.preventDefault();
            addMutation.mutate();
          }}
          className="p-5 grid grid-cols-1 sm:grid-cols-3 gap-3 items-end"
        >
          <div>
            <label className="block text-xs text-slate-300 mb-1">Nickname</label>
            <input
              type="text"
              required
              value={nickname}
              onChange={(e) => setNickname(e.target.value)}
              placeholder="Diya Savings"
              className="w-full rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-sm text-white"
            />
          </div>
          <div>
            <label className="block text-xs text-slate-300 mb-1">Q-Vault Account Number</label>
            <input
              type="text"
              required
              value={accountNumber}
              onChange={(e) => setAccountNumber(e.target.value)}
              placeholder="4096XXXXXXXXXX"
              className="w-full rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-sm text-white font-mono"
            />
          </div>
          <Button type="submit" loading={addMutation.isPending}>
            <UserPlus className="h-4 w-4" />
            Save Beneficiary
          </Button>
        </form>
      </Card>

      <Card>
        <CardHeader title="Saved Recipients" />
        <div className="p-5">
          {listQuery.isLoading ? (
            <Spinner label="Loading beneficiaries..." />
          ) : !listQuery.data?.length ? (
            <EmptyState
              icon={<Users className="h-8 w-8" />}
              title="No saved beneficiaries"
              description="Add a verified Q-Vault recipient account above for faster transfers."
            />
          ) : (
            <div className="divide-y divide-slate-800">
              {listQuery.data.map((b) => (
                <div key={b.id} className="py-3 flex items-center justify-between gap-4">
                  <div>
                    <div className="text-sm font-semibold text-white">
                      {b.nickname}{' '}
                      <span className="text-xs font-normal text-slate-400">
                        ({b.beneficiary_name})
                      </span>
                    </div>
                    <div className="text-xs font-mono text-slate-400 mt-0.5">
                      {b.masked_account_number} · Added {formatDateTime(b.created_at)}
                    </div>
                  </div>
                  <Button
                    variant="ghost"
                    className="text-rose-400 hover:text-rose-300"
                    onClick={() => deleteMutation.mutate(b.id)}
                  >
                    <Trash2 className="h-4 w-4" />
                  </Button>
                </div>
              ))}
            </div>
          )}
        </div>
      </Card>
    </div>
  );
};
