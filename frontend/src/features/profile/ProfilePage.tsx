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
        <h1 className="font-display text-2xl font-bold text-[#111613]">Identity Profile</h1>
        <p className="text-xs text-[#58635B] mt-1">Manage your Q-Vault contact information.</p>
      </div>

      {msg && <AlertBanner tone="success" message={msg} />}
      {err && <AlertBanner tone="error" message={err} />}

      <Card>
        <CardHeader
          title={user?.email ?? ''}
          subtitle="Verified institutional identity"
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
          <div className="flex items-center gap-3 pb-2 text-[#111613]">
            <div className="h-10 w-10 rounded-full bg-[#D4C4BA] flex items-center justify-center text-[#111613]">
              <UserCircle className="h-5 w-5" />
            </div>
            <div className="text-xs text-[#58635B]">Account status: {user?.status}</div>
          </div>

          <div>
            <label className="block text-xs font-medium text-[#2F3A33] mb-1">Full Name</label>
            <input
              type="text"
              required
              value={fullName}
              onChange={(e) => setFullName(e.target.value)}
              className="qv-input"
            />
          </div>

          <div>
            <label className="block text-xs font-medium text-[#2F3A33] mb-1">Phone Number</label>
            <input
              type="text"
              required
              value={phone}
              onChange={(e) => setPhone(e.target.value)}
              className="qv-input"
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
