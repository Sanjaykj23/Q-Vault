import React, { useState } from 'react';
import { useMutation } from '@tanstack/react-query';
import { Save, UserCircle } from 'lucide-react';
import { useAuth } from '../../context/AuthContext';
import { authService } from '../../services/auth';
import { AlertBanner, Badge, Button, Card, CardHeader } from '../../components/ui/primitives';
import { extractApiErrorMessage } from '../../utils/format';

export const ProfilePage: React.FC = () => {
  const { user, refreshUser } = useAuth();
  const [fullName, setFullName] = useState(user?.full_name ?? '');
  const [phone, setPhone] = useState(user?.phone ?? '');
  const [msg, setMsg] = useState<string | null>(null);
  const [err, setErr] = useState<string | null>(null);

  const mutation = useMutation({
    mutationFn: () => authService.updateProfile({ full_name: fullName, phone }),
    onSuccess: async () => {
      setErr(null);
      setMsg('Profile updated successfully.');
      await refreshUser();
    },
    onError: (e) => {
      setMsg(null);
      setErr(extractApiErrorMessage(e));
    },
  });

  return (
    <div className="space-y-6 max-w-2xl">
      <div>
        <h1 className="text-2xl font-bold text-white">Identity Profile</h1>
        <p className="text-xs text-slate-400 mt-1">Manage your Q-Vault contact information.</p>
      </div>

      {msg && <AlertBanner tone="success" message={msg} />}
      {err && <AlertBanner tone="error" message={err} />}

      <Card>
        <CardHeader
          title={user?.email ?? ''}
          subtitle="Verified customer identity"
          action={
            <div className="flex gap-1.5">
              {user?.roles.map((r) => (
                <Badge key={r} tone="blue">
                  {r}
                </Badge>
              ))}
            </div>
          }
        />
        <form
          onSubmit={(e) => {
            e.preventDefault();
            mutation.mutate();
          }}
          className="p-6 space-y-4"
        >
          <div className="flex items-center gap-3 pb-2 text-slate-300">
            <UserCircle className="h-9 w-9 text-blue-400" />
            <div className="text-xs text-slate-400">Account status: {user?.status}</div>
          </div>

          <div>
            <label className="block text-xs text-slate-300 mb-1">Full Name</label>
            <input
              type="text"
              required
              value={fullName}
              onChange={(e) => setFullName(e.target.value)}
              className="w-full rounded-lg border border-slate-700 bg-slate-950 px-3.5 py-2.5 text-sm text-white"
            />
          </div>

          <div>
            <label className="block text-xs text-slate-300 mb-1">Phone Number</label>
            <input
              type="text"
              required
              value={phone}
              onChange={(e) => setPhone(e.target.value)}
              className="w-full rounded-lg border border-slate-700 bg-slate-950 px-3.5 py-2.5 text-sm text-white"
            />
          </div>

          <Button type="submit" loading={mutation.isPending}>
            <Save className="h-4 w-4" />
            Save Profile
          </Button>
        </form>
      </Card>
    </div>
  );
};
