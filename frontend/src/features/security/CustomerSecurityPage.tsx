import React, { useState } from 'react';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { useNavigate } from 'react-router-dom';
import { KeyRound, LogOut, ShieldCheck, Trash2 } from 'lucide-react';
import { authService } from '../../services/auth';
import { useAuth } from '../../context/AuthContext';
import {
  AlertBanner,
  Badge,
  Button,
  Card,
  CardHeader,
  Spinner,
} from '../../components/ui/primitives';
import { extractApiErrorMessage, formatDateTime } from '../../utils/format';

export const CustomerSecurityPage: React.FC = () => {
  const { logout } = useAuth();
  const navigate = useNavigate();
  const queryClient = useQueryClient();

  const [currentPw, setCurrentPw] = useState('');
  const [newPw, setNewPw] = useState('');
  const [pwMsg, setPwMsg] = useState<string | null>(null);
  const [pwErr, setPwErr] = useState<string | null>(null);

  const sessionsQuery = useQuery({
    queryKey: ['auth-sessions'],
    queryFn: authService.listSessions,
  });

  const revokeMutation = useMutation({
    mutationFn: (id: string) => authService.revokeSession(id),
    onSuccess: () => void queryClient.invalidateQueries({ queryKey: ['auth-sessions'] }),
  });

  const logoutAllMutation = useMutation({
    mutationFn: authService.logoutAll,
    onSuccess: async () => {
      await logout();
      navigate('/login');
    },
  });

  const changePwMutation = useMutation({
    mutationFn: () => authService.changePassword(currentPw, newPw),
    onSuccess: () => {
      setPwErr(null);
      setPwMsg('Password updated and all active sessions revoked. Redirecting to login...');
      window.setTimeout(() => navigate('/login'), 1500);
    },
    onError: (err) => {
      setPwMsg(null);
      setPwErr(extractApiErrorMessage(err));
    },
  });

  return (
    <div className="space-y-6 max-w-4xl">
      <div>
        <h1 className="text-2xl font-bold text-white">Security &amp; Active Sessions</h1>
        <p className="text-xs text-slate-400 mt-1">
          Server-side session revocation, refresh-token family protection, and Argon2id credentials.
        </p>
      </div>

      <AlertBanner
        tone="info"
        title="Transport & PQC Boundary"
        message="Server-side PQC protocol demonstration — browser transport currently protected by TLS. Authentication tokens are stored strictly in HttpOnly cookies, never localStorage."
      />

      {/* Active Sessions */}
      <Card>
        <CardHeader
          title="Authenticated Sessions"
          subtitle="Revoke compromised or stale device sessions immediately"
          action={
            <Button
              variant="danger"
              className="text-xs py-1.5 px-3"
              loading={logoutAllMutation.isPending}
              onClick={() => logoutAllMutation.mutate()}
            >
              <LogOut className="h-3.5 w-3.5" />
              Revoke All Devices
            </Button>
          }
        />
        <div className="p-5">
          {sessionsQuery.isLoading ? (
            <Spinner label="Loading active sessions..." />
          ) : (
            <div className="divide-y divide-slate-800">
              {sessionsQuery.data?.map((s) => (
                <div key={s.id} className="py-3 flex flex-wrap items-center justify-between gap-3">
                  <div>
                    <div className="flex items-center gap-2">
                      <span className="text-xs font-semibold text-white">
                        {s.device_information}
                      </span>
                      {s.is_current && <Badge tone="blue">Current</Badge>}
                      {s.revoked_at ? (
                        <Badge tone="rose">Revoked</Badge>
                      ) : (
                        <Badge tone="emerald">Active</Badge>
                      )}
                    </div>
                    <div className="text-[11px] text-slate-400 mt-0.5">
                      IP: {s.ip_address} · Last used: {formatDateTime(s.last_used_at)} · Expires:{' '}
                      {formatDateTime(s.expires_at)}
                    </div>
                  </div>
                  {!s.revoked_at && !s.is_current && (
                    <Button
                      variant="ghost"
                      className="text-rose-400 hover:text-rose-300 text-xs"
                      onClick={() => revokeMutation.mutate(s.id)}
                    >
                      <Trash2 className="h-3.5 w-3.5" />
                      Revoke
                    </Button>
                  )}
                </div>
              ))}
            </div>
          )}
        </div>
      </Card>

      {/* Change Password */}
      <Card>
        <CardHeader
          title="Change Password"
          subtitle="Updating your password invalidates all existing refresh token families"
        />
        <form
          onSubmit={(e) => {
            e.preventDefault();
            changePwMutation.mutate();
          }}
          className="p-6 space-y-4 max-w-md"
        >
          {pwMsg && <AlertBanner tone="success" message={pwMsg} />}
          {pwErr && <AlertBanner tone="error" message={pwErr} />}
          <div>
            <label className="block text-xs text-slate-300 mb-1">Current Password</label>
            <input
              type="password"
              required
              value={currentPw}
              onChange={(e) => setCurrentPw(e.target.value)}
              className="w-full rounded-lg border border-slate-700 bg-slate-950 px-3.5 py-2 text-sm text-white"
            />
          </div>
          <div>
            <label className="block text-xs text-slate-300 mb-1">New Password</label>
            <input
              type="password"
              required
              value={newPw}
              onChange={(e) => setNewPw(e.target.value)}
              placeholder="Min 10 chars, upper, lower, digit, symbol"
              className="w-full rounded-lg border border-slate-700 bg-slate-950 px-3.5 py-2 text-sm text-white"
            />
          </div>
          <Button type="submit" loading={changePwMutation.isPending}>
            <KeyRound className="h-4 w-4" />
            Update Password
          </Button>
        </form>
      </Card>

      <div className="flex items-center gap-2 text-xs text-slate-400">
        <ShieldCheck className="h-4 w-4 text-emerald-400" />
        Argon2id memory-hard credential protection enabled.
      </div>
    </div>
  );
};
