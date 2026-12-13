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
        <h1 className="font-display text-2xl font-bold text-[#111613]">Employee Directory</h1>
        <p className="text-xs text-[#58635B] mt-1">
          Authorized institutional staff across Retail, Treasury, Security Assurance, and Admin.
        </p>
      </div>

      <Card>
        <CardHeader title="Staff Roster" action={<Users className="h-4 w-4 text-[#58635B]" />} />
        <div className="p-5 overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead className="border-b border-[#E5EAE3] text-[#58635B] uppercase">
              <tr>
                <th className="py-2.5 pr-3">Code</th>
                <th className="py-2.5 pr-3">Name</th>
                <th className="py-2.5 pr-3">Department</th>
                <th className="py-2.5 pr-3">Branch</th>
                <th className="py-2.5 pr-3">Email</th>
                <th className="py-2.5">Roles</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-[#EEF2ED]">
              {dirQuery.data?.map((emp) => (
                <tr key={emp.id} className="hover:bg-[#F7F8F5]">
                  <td className="py-3 pr-3 font-mono font-semibold text-[#1D4734]">
                    {emp.employee_code ?? '—'}
                  </td>
                  <td className="py-3 pr-3 font-semibold text-[#111613]">{emp.full_name}</td>
                  <td className="py-3 pr-3 text-[#2F3A33]">{emp.department ?? '—'}</td>
                  <td className="py-3 pr-3 text-[#2F3A33]">{emp.branch ?? '—'}</td>
                  <td className="py-3 pr-3 text-[#58635B]">{emp.email}</td>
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
