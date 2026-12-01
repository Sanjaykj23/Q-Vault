import React from 'react';
import { useQuery } from '@tanstack/react-query';
import { Users } from 'lucide-react';
import { apiClient } from '../../services/api';
import type { EmployeeProfile } from '../../types';
import { Badge, Card, CardHeader, Spinner } from '../../components/ui/primitives';

export const EmployeeDirectoryPage: React.FC = () => {
  const dirQuery = useQuery({
    queryKey: ['employee-directory'],
    queryFn: async () => (await apiClient.get<EmployeeProfile[]>('/employees')).data,
  });

  if (dirQuery.isLoading) return <Spinner label="Loading employee directory..." />;

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-white">Employee Directory</h1>
        <p className="text-xs text-slate-400 mt-1">
          Authorized institutional staff across Retail, Treasury, Security Assurance, and Admin.
        </p>
      </div>

      <Card>
        <CardHeader title="Staff Roster" action={<Users className="h-4 w-4 text-slate-400" />} />
        <div className="p-5 overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead className="border-b border-slate-800 text-slate-400 uppercase">
              <tr>
                <th className="py-2 pr-3">Code</th>
                <th className="py-2 pr-3">Name</th>
                <th className="py-2 pr-3">Department</th>
                <th className="py-2 pr-3">Branch</th>
                <th className="py-2 pr-3">Email</th>
                <th className="py-2">Roles</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-800/70">
              {dirQuery.data?.map((emp) => (
                <tr key={emp.id}>
                  <td className="py-3 pr-3 font-mono text-blue-300">{emp.employee_code ?? '—'}</td>
                  <td className="py-3 pr-3 font-medium text-white">{emp.full_name}</td>
                  <td className="py-3 pr-3 text-slate-300">{emp.department ?? '—'}</td>
                  <td className="py-3 pr-3 text-slate-300">{emp.branch ?? '—'}</td>
                  <td className="py-3 pr-3 text-slate-400">{emp.email}</td>
                  <td className="py-3">
                    <div className="flex flex-wrap gap-1">
                      {emp.roles.map((r) => (
                        <Badge key={r} tone="blue">
                          {r}
                        </Badge>
                      ))}
                    </div>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </Card>
    </div>
  );
};
