import React from 'react';
import { useQuery } from '@tanstack/react-query';
import { Building2, MessageSquareLock, ShieldAlert, ShieldCheck } from 'lucide-react';
import { apiClient } from '../../services/api';
import type { EmployeeDashboardData } from '../../types';
import { Badge, Card, CardHeader, Spinner, StatTile } from '../../components/ui/primitives';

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
          <h1 className="font-display text-2xl font-bold text-[#111613]">
            Employee Operations Portal
          </h1>
          <p className="text-xs text-[#58635B] mt-1">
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
        <StatTile
          tone="sand"
          tag="AES-256-GCM"
          label="Unread Internal Messages"
          value={data.unread_messages_count}
          sublabel="Server-mediated encrypted channels"
          icon={<MessageSquareLock className="h-4 w-4" />}
        />
        <StatTile
          tone="rose"
          tag={`${data.recent_security_events_count} Total`}
          label="High/Critical Alerts"
          value={data.active_security_alerts_count}
          sublabel="Security telemetry queue"
          icon={<ShieldAlert className="h-4 w-4" />}
        />
        <StatTile
          tone="teal"
          tag="LEDGER"
          label="Active Customer Accounts"
          value={data.total_accounts_count}
          sublabel="PostgreSQL ledger backed"
          icon={<Building2 className="h-4 w-4" />}
        />
        <StatTile
          tone="copper"
          tag="SETTLED"
          label="Completed Transfers"
          value={data.total_completed_transfers_count}
          sublabel="Double-entry verified"
          icon={<ShieldCheck className="h-4 w-4" />}
        />
      </div>

      <Card>
        <CardHeader
          title="Cryptographic Operational Suite"
          subtitle="Active backend protocol stack"
        />
        <div className="p-5 text-xs text-[#1D4734] font-mono font-medium bg-[#F7F8F5] rounded-b-2xl">
          {data.pqc_algorithm_suite}
        </div>
      </Card>
    </div>
  );
};
