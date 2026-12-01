import React from 'react';
import { useQuery } from '@tanstack/react-query';
import { Building2, MessageSquareLock, ShieldAlert, ShieldCheck } from 'lucide-react';
import { apiClient } from '../../services/api';
import type { EmployeeDashboardData } from '../../types';
import { Badge, Card, CardHeader, Spinner } from '../../components/ui/primitives';

export const EmployeeDashboardPage: React.FC = () => {
  const dashQuery = useQuery({
    queryKey: ['employee-dashboard'],
    queryFn: async () =>
      (await apiClient.get<EmployeeDashboardData>('/employees/dashboard')).data,
  });

  if (dashQuery.isLoading) return <Spinner label="Loading employee operations desk..." />;
  const data = dashQuery.data;
  if (!data) return null;

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-white">Employee Operations Portal</h1>
          <p className="text-xs text-slate-400 mt-1">
            {data.employee.full_name} · {data.employee.employee_code} · {data.employee.department} ({data.employee.branch})
          </p>
        </div>
        <div className="flex gap-1.5">
          {data.employee.roles.map((r) => (
            <Badge key={r} tone="blue">
              {r}
            </Badge>
          ))}
        </div>
      </div>

      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
        <Card className="p-5">
          <div className="flex items-center justify-between text-xs text-slate-400">
            <span>Unread Internal Messages</span>
            <MessageSquareLock className="h-4 w-4 text-blue-400" />
          </div>
          <div className="mt-2 text-2xl font-bold text-white">{data.unread_messages_count}</div>
          <div className="mt-1 text-xs text-slate-400">AES-256-GCM protected</div>
        </Card>

        <Card className="p-5">
          <div className="flex items-center justify-between text-xs text-slate-400">
            <span>High/Critical Security Alerts</span>
            <ShieldAlert className="h-4 w-4 text-rose-400" />
          </div>
          <div className="mt-2 text-2xl font-bold text-rose-300">
            {data.active_security_alerts_count}
          </div>
          <div className="mt-1 text-xs text-slate-400">
            Out of {data.recent_security_events_count} total events
          </div>
        </Card>

        <Card className="p-5">
          <div className="flex items-center justify-between text-xs text-slate-400">
            <span>Active Customer Accounts</span>
            <Building2 className="h-4 w-4 text-emerald-400" />
          </div>
          <div className="mt-2 text-2xl font-bold text-white">{data.total_accounts_count}</div>
          <div className="mt-1 text-xs text-slate-400">PostgreSQL ledger backed</div>
        </Card>

        <Card className="p-5">
          <div className="flex items-center justify-between text-xs text-slate-400">
            <span>Completed Transfers</span>
            <ShieldCheck className="h-4 w-4 text-blue-400" />
          </div>
          <div className="mt-2 text-2xl font-bold text-white">
            {data.total_completed_transfers_count}
          </div>
          <div className="mt-1 text-xs text-slate-400">Double-entry verified</div>
        </Card>
      </div>

      <Card>
        <CardHeader
          title="Cryptographic Operational Suite"
          subtitle="Active backend protocol stack"
        />
        <div className="p-5 text-xs text-slate-300 font-mono">{data.pqc_algorithm_suite}</div>
      </Card>
    </div>
  );
};
