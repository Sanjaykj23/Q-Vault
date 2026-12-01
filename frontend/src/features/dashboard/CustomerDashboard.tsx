import React, { useState } from 'react';
import { Link } from 'react-router-dom';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import {
  ArrowDownLeft,
  ArrowUpRight,
  FileDown,
  Send,
  ShieldCheck,
  Wallet,
} from 'lucide-react';
import { apiClient } from '../../services/api';
import { useAuth } from '../../context/AuthContext';
import type {
  AccountSummaryDashboard,
  LoginActivityItem,
  PaginatedTransactions,
  TransferReceipt,
} from '../../types';
import {
  AlertBanner,
  Badge,
  Button,
  Card,
  CardHeader,
  EmptyState,
  Spinner,
} from '../../components/ui/primitives';
import {
  extractApiErrorMessage,
  formatDateTime,
  formatINRFromPaise,
  generateIdempotencyKey,
} from '../../utils/format';

export const CustomerDashboard: React.FC = () => {
  const { user } = useAuth();
  const queryClient = useQueryClient();

  const [receiverNumber, setReceiverNumber] = useState('');
  const [amountInr, setAmountInr] = useState('');
  const [description, setDescription] = useState('Quick Transfer');
  const [quickError, setQuickError] = useState<string | null>(null);
  const [quickReceipt, setQuickReceipt] = useState<TransferReceipt | null>(null);

  const summaryQuery = useQuery({
    queryKey: ['accounts-summary'],
    queryFn: async () => (await apiClient.get<AccountSummaryDashboard>('/accounts/summary')).data,
  });

  const txQuery = useQuery({
    queryKey: ['recent-transactions'],
    queryFn: async () =>
      (await apiClient.get<PaginatedTransactions>('/payments/history?page=1&page_size=6')).data,
  });

  const loginActivityQuery = useQuery({
    queryKey: ['login-activity'],
    queryFn: async () => (await apiClient.get<LoginActivityItem[]>('/auth/login-activity')).data,
  });

  const quickTransferMutation = useMutation({
    mutationFn: async () => {
      const amountPaise = Math.round(Number(amountInr) * 100);
      if (!Number.isFinite(amountPaise) || amountPaise <= 0) {
        throw new Error('Enter a valid positive amount in INR.');
      }
      const primaryAcct = summaryQuery.data?.accounts[0];
      const res = await apiClient.post<TransferReceipt>('/payments/transfer', {
        sender_account_id: primaryAcct?.id,
        receiver_account_number: receiverNumber.trim(),
        amount_paise: amountPaise,
        currency: 'INR',
        description: description.trim() || 'Quick Transfer',
        idempotency_key: generateIdempotencyKey(),
      });
      return res.data;
    },
    onSuccess: (receipt) => {
      setQuickError(null);
      setQuickReceipt(receipt);
      setReceiverNumber('');
      setAmountInr('');
      void queryClient.invalidateQueries({ queryKey: ['accounts-summary'] });
      void queryClient.invalidateQueries({ queryKey: ['recent-transactions'] });
    },
    onError: (err) => {
      setQuickReceipt(null);
      setQuickError(extractApiErrorMessage(err, 'Transfer failed.'));
    },
  });

  const handleDownloadStatement = async (accountId: string, format: 'pdf' | 'csv') => {
    const res = await apiClient.get<Blob>(`/accounts/${accountId}/statement?format=${format}`, {
      responseType: 'blob',
    });
    const url = window.URL.createObjectURL(res.data);
    const link = document.createElement('a');
    link.href = url;
    link.download = `qvault-statement-${accountId}.${format}`;
    link.click();
    window.URL.revokeObjectURL(url);
  };

  if (summaryQuery.isLoading) {
    return <Spinner label="Loading Q-Vault banking ledger..." />;
  }

  if (summaryQuery.isError) {
    return (
      <AlertBanner
        tone="error"
        title="Unable to load banking summary"
        message={extractApiErrorMessage(summaryQuery.error)}
      />
    );
  }

  const summary = summaryQuery.data;
  const primarySavings =
    summary?.accounts.find((a) => a.account_type === 'SAVINGS') ?? summary?.accounts[0];

  return (
    <div className="space-y-6">
      {/* Greeting & Security Status */}
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-white">Welcome back, {user?.full_name}</h1>
          <p className="text-xs text-slate-400 mt-1">
            Authoritative double-entry INR ledger · All balances synchronized with PostgreSQL
          </p>
        </div>
        <div className="flex items-center gap-2">
          <Badge tone="emerald">
            <ShieldCheck className="h-3.5 w-3.5" />
            PQC Server Protection Active
          </Badge>
          {primarySavings && (
            <Button
              variant="secondary"
              className="text-xs py-1.5 px-3"
              onClick={() => void handleDownloadStatement(primarySavings.id, 'pdf')}
            >
              <FileDown className="h-3.5 w-3.5" />
              Download PDF Statement
            </Button>
          )}
        </div>
      </div>

      {/* Top KPI Cards */}
      <div className="grid grid-cols-1 sm:grid-cols-2 xl:grid-cols-4 gap-4">
        <Card className="p-5">
          <div className="flex items-center justify-between text-xs text-slate-400">
            <span>Total Balance</span>
            <Wallet className="h-4 w-4 text-blue-400" />
          </div>
          <div className="mt-2 text-2xl font-bold text-white">
            {formatINRFromPaise(summary?.total_balance_paise ?? 0)}
          </div>
          <div className="mt-2 text-xs text-slate-400">
            Across {summary?.accounts.length ?? 0} active account(s)
          </div>
        </Card>

        <Card className="p-5">
          <div className="flex items-center justify-between text-xs text-slate-400">
            <span>Primary Savings</span>
            <Badge tone={primarySavings?.status === 'ACTIVE' ? 'emerald' : 'amber'}>
              {primarySavings?.status ?? 'NONE'}
            </Badge>
          </div>
          <div className="mt-2 text-xl font-bold text-white">
            {formatINRFromPaise(primarySavings?.balance_paise ?? 0)}
          </div>
          <div className="mt-2 text-xs font-mono text-slate-400">
            {primarySavings?.masked_account_number ?? '—'}
          </div>
        </Card>

        <Card className="p-5">
          <div className="flex items-center justify-between text-xs text-slate-400">
            <span>Sent This Month</span>
            <ArrowUpRight className="h-4 w-4 text-rose-400" />
          </div>
          <div className="mt-2 text-2xl font-bold text-rose-300">
            {formatINRFromPaise(summary?.sent_this_month_paise ?? 0)}
          </div>
          <div className="mt-2 text-xs text-slate-400">Verified DEBIT postings</div>
        </Card>

        <Card className="p-5">
          <div className="flex items-center justify-between text-xs text-slate-400">
            <span>Received This Month</span>
            <ArrowDownLeft className="h-4 w-4 text-emerald-400" />
          </div>
          <div className="mt-2 text-2xl font-bold text-emerald-300">
            {formatINRFromPaise(summary?.received_this_month_paise ?? 0)}
          </div>
          <div className="mt-2 text-xs text-slate-400">Verified CREDIT postings</div>
        </Card>
      </div>

      {/* Main Grid: Recent Transactions + Quick Transfer */}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        <Card className="lg:col-span-2">
          <CardHeader
            title="Recent Transactions"
            subtitle="Latest immutable ledger entries"
            action={
              <Link to="/transactions" className="text-xs font-medium text-blue-400 hover:text-blue-300">
                View all
              </Link>
            }
          />
          <div className="p-5">
            {txQuery.isLoading ? (
              <Spinner label="Loading transactions..." />
            ) : !txQuery.data?.items.length ? (
              <EmptyState
                title="No transactions yet"
                description="Initiate a transfer or receive funds to see your double-entry ledger entries here."
              />
            ) : (
              <div className="divide-y divide-slate-800/80">
                {txQuery.data.items.map((tx) => (
                  <div key={tx.id} className="py-3 flex items-center justify-between gap-4">
                    <div className="min-w-0">
                      <div className="flex items-center gap-2">
                        <span className="text-sm font-medium text-slate-100 truncate">
                          {tx.description || tx.transaction_type}
                        </span>
                        <Badge tone={tx.direction === 'CREDIT' ? 'emerald' : 'slate'}>
                          {tx.direction}
                        </Badge>
                      </div>
                      <div className="mt-0.5 text-xs text-slate-400">
                        <span className="font-mono">{tx.reference_id}</span> · {formatDateTime(tx.created_at)}
                      </div>
                    </div>
                    <div className="text-right shrink-0">
                      <div
                        className={`text-sm font-semibold ${
                          tx.direction === 'CREDIT' ? 'text-emerald-400' : 'text-slate-100'
                        }`}
                      >
                        {tx.direction === 'CREDIT' ? '+' : '-'}
                        {formatINRFromPaise(tx.amount_paise)}
                      </div>
                      <div className="text-[11px] text-slate-500">{tx.status}</div>
                    </div>
                  </div>
                ))}
              </div>
            )}
          </div>
        </Card>

        {/* Quick Transfer */}
        <Card>
          <CardHeader title="Quick Transfer" subtitle="Atomic idempotent INR transfer" />
          <div className="p-5 space-y-4">
            {quickError && <AlertBanner tone="error" message={quickError} />}
            {quickReceipt && (
              <AlertBanner
                tone="success"
                title="Transfer Completed"
                message={`Ref ${quickReceipt.reference_id} · ${formatINRFromPaise(quickReceipt.amount_paise)}`}
              />
            )}
            <form
              onSubmit={(e) => {
                e.preventDefault();
                quickTransferMutation.mutate();
              }}
              className="space-y-3"
            >
              <div>
                <label className="block text-xs text-slate-300 mb-1">Recipient Account Number</label>
                <input
                  type="text"
                  required
                  value={receiverNumber}
                  onChange={(e) => setReceiverNumber(e.target.value)}
                  placeholder="4096XXXXXXXXXX"
                  className="w-full rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-sm text-white placeholder-slate-500 focus:border-blue-500 focus:outline-none"
                />
              </div>
              <div>
                <label className="block text-xs text-slate-300 mb-1">Amount (INR)</label>
                <input
                  type="number"
                  step="0.01"
                  min="1"
                  required
                  value={amountInr}
                  onChange={(e) => setAmountInr(e.target.value)}
                  placeholder="500.00"
                  className="w-full rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-sm text-white placeholder-slate-500 focus:border-blue-500 focus:outline-none"
                />
              </div>
              <div>
                <label className="block text-xs text-slate-300 mb-1">Description</label>
                <input
                  type="text"
                  value={description}
                  onChange={(e) => setDescription(e.target.value)}
                  className="w-full rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-sm text-white focus:border-blue-500 focus:outline-none"
                />
              </div>
              <Button type="submit" loading={quickTransferMutation.isPending} className="w-full">
                <Send className="h-4 w-4" />
                Send INR Now
              </Button>
            </form>
            <div className="text-[11px] text-slate-400">
              Need beneficiary selection or confirmation review?{' '}
              <Link to="/transfers" className="text-blue-400 hover:underline">
                Open full transfer desk
              </Link>
              .
            </div>
          </div>
        </Card>
      </div>

      {/* Recent Login Activity & Security Status */}
      <Card>
        <CardHeader
          title="Recent Login Activity"
          subtitle="Server-side PQC-hardened session audit"
          action={
            <Link to="/security" className="text-xs font-medium text-blue-400 hover:text-blue-300">
              Manage active sessions
            </Link>
          }
        />
        <div className="p-5">
          {loginActivityQuery.isLoading ? (
            <Spinner label="Loading login audit..." />
          ) : !loginActivityQuery.data?.length ? (
            <div className="text-xs text-slate-400">No recent authentication events recorded.</div>
          ) : (
            <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-3">
              {loginActivityQuery.data.slice(0, 6).map((evt, idx) => (
                <div
                  key={`${evt.timestamp}-${idx}`}
                  className="rounded-lg border border-slate-800 bg-slate-950/60 p-3 flex items-center justify-between"
                >
                  <div>
                    <div className="text-xs font-semibold text-slate-200">{evt.action}</div>
                    <div className="text-[11px] text-slate-400 mt-0.5">
                      IP: {evt.ip_address} · {formatDateTime(evt.timestamp)}
                    </div>
                  </div>
                  <Badge tone={evt.outcome === 'SUCCESS' ? 'emerald' : 'rose'}>
                    {evt.outcome}
                  </Badge>
                </div>
              ))}
            </div>
          )}
        </div>
      </Card>
    </div>
  );
};
