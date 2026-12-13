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
        <h1 className="font-display text-2xl font-bold text-[#111613]">Verified Beneficiaries</h1>
        <p className="text-xs text-[#58635B] mt-1">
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
            <label className="block text-xs font-medium text-[#2F3A33] mb-1">Nickname</label>
            <input
              type="text"
              required
              value={nickname}
              onChange={(e) => setNickname(e.target.value)}
              placeholder="Diya Savings"
              className="qv-input"
            />
          </div>
          <div>
            <label className="block text-xs font-medium text-[#2F3A33] mb-1">
              Q-Vault Account Number
            </label>
            <input
              type="text"
              required
              value={accountNumber}
              onChange={(e) => setAccountNumber(e.target.value)}
              placeholder="4096XXXXXXXXXX"
              className="qv-input font-mono"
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
            <div className="divide-y divide-[#E9EEE7]">
              {listQuery.data.map((b) => (
                <div key={b.id} className="py-3.5 flex items-center justify-between gap-4">
                  <div>
                    <div className="text-sm font-semibold text-[#111613]">
                      {b.nickname}{' '}
                      <span className="text-xs font-normal text-[#58635B]">
                        ({b.beneficiary_name})
                      </span>
                    </div>
                    <div className="text-xs font-mono text-[#58635B] mt-0.5">
                      {b.masked_account_number} · Added {formatDateTime(b.created_at)}
                    </div>
                  </div>
                  <Button
                    variant="ghost"
                    className="text-[#B91C1C] hover:bg-[#FEE2E2]"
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
