import React, { useState } from 'react';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { useForm } from 'react-hook-form';
import { zodResolver } from '@hookform/resolvers/zod';
import { z } from 'zod';
import { CheckCircle2, Send, ShieldCheck } from 'lucide-react';
import { apiClient } from '../../services/api';
import type { Account, Beneficiary, TransferReceipt } from '../../types';
import {
  AlertBanner,
  Badge,
  Button,
  Card,
  CardHeader,
  Spinner,
} from '../../components/ui/primitives';
import {
  extractApiErrorMessage,
  formatDateTime,
  formatINRFromPaise,
  generateIdempotencyKey,
} from '../../utils/format';

const transferSchema = z.object({
  sender_account_id: z.string().min(1, 'Select a sender account'),
  receiver_account_number: z.string().min(10, 'Enter a valid recipient account number'),
  amount_inr: z
    .string()
    .refine((v) => Number(v) > 0 && Number(v) <= 100000, 'Amount must be between ₹0.01 and ₹1,00,000'),
  description: z.string().max(255).optional(),
});

type TransferForm = z.infer<typeof transferSchema>;

export const TransfersPage: React.FC = () => {
  const queryClient = useQueryClient();
  const [confirming, setConfirming] = useState<TransferForm | null>(null);
  const [idemKey, setIdemKey] = useState<string>(generateIdempotencyKey());
  const [receipt, setReceipt] = useState<TransferReceipt | null>(null);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);

  const accountsQuery = useQuery({
    queryKey: ['accounts'],
    queryFn: async () => (await apiClient.get<Account[]>('/accounts')).data,
  });

  const beneficiariesQuery = useQuery({
    queryKey: ['beneficiaries'],
    queryFn: async () => (await apiClient.get<Beneficiary[]>('/beneficiaries')).data,
  });

  const {
    register,
    handleSubmit,
    setValue,
    reset,
    formState: { errors },
  } = useForm<TransferForm>({
    resolver: zodResolver(transferSchema),
  });

  const transferMutation = useMutation({
    mutationFn: async (form: TransferForm) => {
      const amountPaise = Math.round(Number(form.amount_inr) * 100);
      const res = await apiClient.post<TransferReceipt>('/payments/transfer', {
        sender_account_id: form.sender_account_id,
        receiver_account_number: form.receiver_account_number.trim(),
        amount_paise: amountPaise,
        currency: 'INR',
        description: form.description?.trim() || 'Internal Transfer',
        idempotency_key: idemKey,
      });
      return res.data;
    },
    onSuccess: (data) => {
      setReceipt(data);
      setConfirming(null);
      setErrorMsg(null);
      setIdemKey(generateIdempotencyKey());
      reset();
      void queryClient.invalidateQueries({ queryKey: ['accounts'] });
      void queryClient.invalidateQueries({ queryKey: ['accounts-summary'] });
      void queryClient.invalidateQueries({ queryKey: ['recent-transactions'] });
    },
    onError: (err) => {
      setConfirming(null);
      setErrorMsg(extractApiErrorMessage(err, 'Transfer rejected.'));
    },
  });

  if (accountsQuery.isLoading) return <Spinner label="Loading transfer desk..." />;

  const activeAccounts = accountsQuery.data?.filter((a) => a.status === 'ACTIVE') ?? [];

  return (
    <div className="space-y-6 max-w-4xl">
      <div>
        <h1 className="text-2xl font-bold text-white">Funds Transfer Desk</h1>
        <p className="text-xs text-slate-400 mt-1">
          Atomic PostgreSQL row-locked double-entry execution with idempotency protection.
        </p>
      </div>

      {errorMsg && <AlertBanner tone="error" title="Transfer Rejected" message={errorMsg} />}

      {receipt && (
        <Card className="border-emerald-500/40 bg-emerald-950/20 p-6 space-y-3">
          <div className="flex items-center justify-between">
            <div className="flex items-center gap-2 text-emerald-300 font-semibold">
              <CheckCircle2 className="h-5 w-5" />
              Transaction Receipt
            </div>
            <Badge tone="emerald">{receipt.status}</Badge>
          </div>
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-3 text-xs">
            <div>
              <span className="text-slate-400">Reference ID:</span>{' '}
              <span className="font-mono text-white">{receipt.reference_id}</span>
            </div>
            <div>
              <span className="text-slate-400">Amount:</span>{' '}
              <span className="font-semibold text-emerald-300">
                {formatINRFromPaise(receipt.amount_paise)}
              </span>
            </div>
            <div>
              <span className="text-slate-400">From:</span>{' '}
              <span className="font-mono text-slate-200">{receipt.sender_masked_account}</span>
            </div>
            <div>
              <span className="text-slate-400">To:</span>{' '}
              <span className="font-mono text-slate-200">{receipt.receiver_masked_account}</span>
            </div>
            <div>
              <span className="text-slate-400">Completed:</span>{' '}
              <span className="text-slate-200">{formatDateTime(receipt.completed_at)}</span>
            </div>
            <div>
              <span className="text-slate-400">Idempotency Key:</span>{' '}
              <span className="font-mono text-slate-300">{receipt.idempotency_key}</span>
            </div>
          </div>
        </Card>
      )}

      {confirming ? (
        <Card className="p-6 border-amber-500/40 space-y-4">
          <div className="flex items-center gap-2 text-amber-300 font-semibold">
            <ShieldCheck className="h-5 w-5" />
            Confirm High-Integrity Transfer
          </div>
          <p className="text-xs text-slate-300">
            Please review all transfer details before committing to the immutable ledger.
          </p>
          <div className="rounded-lg bg-slate-950/80 border border-slate-800 p-4 space-y-2 text-sm">
            <div className="flex justify-between">
              <span className="text-slate-400">Recipient Account</span>
              <span className="font-mono text-white">{confirming.receiver_account_number}</span>
            </div>
            <div className="flex justify-between">
              <span className="text-slate-400">Amount</span>
              <span className="font-bold text-emerald-300">
                {formatINRFromPaise(Math.round(Number(confirming.amount_inr) * 100))}
              </span>
            </div>
            <div className="flex justify-between">
              <span className="text-slate-400">Description</span>
              <span className="text-slate-200">{confirming.description || 'Internal Transfer'}</span>
            </div>
            <div className="flex justify-between">
              <span className="text-slate-400">Idempotency Token</span>
              <span className="font-mono text-xs text-slate-400">{idemKey}</span>
            </div>
          </div>
          <div className="flex gap-3">
            <Button
              variant="emerald"
              loading={transferMutation.isPending}
              onClick={() => transferMutation.mutate(confirming)}
            >
              Confirm &amp; Execute Transfer
            </Button>
            <Button variant="secondary" onClick={() => setConfirming(null)}>
              Edit Details
            </Button>
          </div>
        </Card>
      ) : (
        <Card>
          <CardHeader title="Initiate Internal INR Transfer" subtitle="Protected by CSRF + Idempotency" />
          <form onSubmit={handleSubmit((v) => setConfirming(v))} className="p-6 space-y-4">
            <div>
              <label className="block text-xs font-medium text-slate-300 mb-1.5">From Account</label>
              <select
                defaultValue={activeAccounts[0]?.id ?? ''}
                className="w-full rounded-lg border border-slate-700 bg-slate-950 px-3.5 py-2.5 text-sm text-white"
                {...register('sender_account_id')}
              >
                {activeAccounts.map((a) => (
                  <option key={a.id} value={a.id}>
                    {a.account_type} ({a.masked_account_number}) — {formatINRFromPaise(a.balance_paise)}
                  </option>
                ))}
              </select>
              {errors.sender_account_id && (
                <p className="mt-1 text-xs text-rose-400">{errors.sender_account_id.message}</p>
              )}
            </div>

            {beneficiariesQuery.data && beneficiariesQuery.data.length > 0 && (
              <div>
                <label className="block text-xs font-medium text-slate-300 mb-1.5">
                  Saved Beneficiaries (Optional Quick Fill)
                </label>
                <div className="flex flex-wrap gap-2">
                  {beneficiariesQuery.data.map((b) => (
                    <button
                      type="button"
                      key={b.id}
                      onClick={() => setValue('receiver_account_number', b.account_number)}
                      className="rounded-lg border border-slate-700 bg-slate-900 hover:bg-slate-800 px-3 py-1.5 text-xs text-slate-200 cursor-pointer"
                    >
                      {b.nickname} ({b.masked_account_number})
                    </button>
                  ))}
                </div>
              </div>
            )}

            <div>
              <label className="block text-xs font-medium text-slate-300 mb-1.5">
                Recipient Account Number
              </label>
              <input
                type="text"
                placeholder="4096XXXXXXXXXX"
                className="w-full rounded-lg border border-slate-700 bg-slate-950 px-3.5 py-2.5 text-sm text-white font-mono"
                {...register('receiver_account_number')}
              />
              {errors.receiver_account_number && (
                <p className="mt-1 text-xs text-rose-400">
                  {errors.receiver_account_number.message}
                </p>
              )}
            </div>

            <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
              <div>
                <label className="block text-xs font-medium text-slate-300 mb-1.5">Amount (INR)</label>
                <input
                  type="number"
                  step="0.01"
                  placeholder="2500.00"
                  className="w-full rounded-lg border border-slate-700 bg-slate-950 px-3.5 py-2.5 text-sm text-white"
                  {...register('amount_inr')}
                />
                {errors.amount_inr && (
                  <p className="mt-1 text-xs text-rose-400">{errors.amount_inr.message}</p>
                )}
              </div>

              <div>
                <label className="block text-xs font-medium text-slate-300 mb-1.5">
                  Payment Reference / Note
                </label>
                <input
                  type="text"
                  placeholder="Rent, settlement, etc."
                  className="w-full rounded-lg border border-slate-700 bg-slate-950 px-3.5 py-2.5 text-sm text-white"
                  {...register('description')}
                />
              </div>
            </div>

            <Button type="submit">
              <Send className="h-4 w-4" />
              Review Transfer
            </Button>
          </form>
        </Card>
      )}
    </div>
  );
};
