import React, { useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { useForm } from 'react-hook-form';
import { zodResolver } from '@hookform/resolvers/zod';
import { z } from 'zod';
import { Lock, ShieldCheck } from 'lucide-react';
import { useAuth } from '../../context/AuthContext';
import { AlertBanner, Button, Card } from '../../components/ui/primitives';
import { extractApiErrorMessage } from '../../utils/format';

const loginSchema = z.object({
  email: z.string().email('Enter a valid email address'),
  password: z.string().min(1, 'Password is required'),
});

type LoginForm = z.infer<typeof loginSchema>;

export const Login: React.FC = () => {
  const { login } = useAuth();
  const navigate = useNavigate();
  const [errorMsg, setErrorMsg] = useState<string | null>(null);

  const {
    register,
    handleSubmit,
    formState: { errors, isSubmitting },
  } = useForm<LoginForm>({
    resolver: zodResolver(loginSchema),
  });

  const onSubmit = async (values: LoginForm) => {
    setErrorMsg(null);
    try {
      const user = await login(values);
      if (user.roles.includes('SECURITY_AUDITOR') || user.roles.includes('ADMIN')) {
        navigate('/auditor/dashboard');
      } else if (
        user.roles.includes('BRANCH_TELLER') ||
        user.roles.includes('INTERBANK_TREASURY_OFFICER')
      ) {
        navigate('/employee/dashboard');
      } else {
        navigate('/dashboard');
      }
    } catch (err) {
      setErrorMsg(extractApiErrorMessage(err, 'Invalid email or password.'));
    }
  };

  return (
    <div className="min-h-screen bg-[#E4E8E3] flex flex-col justify-center items-center px-4 py-12">
      <div className="w-full max-w-4xl grid grid-cols-1 md:grid-cols-12 rounded-[28px] overflow-hidden shadow-xl border border-[#CFD7CE] bg-white">
        {/* Left Forest Pine Brand Panel */}
        <div className="md:col-span-5 bg-[#1D4734] text-white p-8 flex flex-col justify-between">
          <div>
            <Link to="/" className="inline-flex items-center gap-2.5 text-white">
              <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-[#E09B6B] text-[#111613]">
                <ShieldCheck className="h-5 w-5" />
              </div>
              <div>
                <div className="font-display text-xl font-bold tracking-tight">Q-Vault</div>
                <div className="text-[11px] text-white/70">Quantum-Safe Digital Banking</div>
              </div>
            </Link>

            <h2 className="mt-8 font-display text-2xl font-bold leading-snug">
              Institutional Vault Access
            </h2>
            <p className="mt-3 text-xs text-white/75 leading-relaxed">
              Sign in as a Customer, Branch Teller, Interbank Treasury Officer, Security Auditor,
              or Administrator using your provisioned credentials.
            </p>
          </div>

          <div className="mt-8 space-y-2.5 text-xs text-white/80">
            <div className="rounded-xl bg-white/10 border border-white/15 p-3">
              <div className="font-semibold text-[#E09B6B]">Session Hardening</div>
              <div className="mt-0.5 text-[11px] text-white/70">
                Argon2id hashing · ES256 JWT HttpOnly cookies · Rotating refresh-token family detection
              </div>
            </div>
          </div>
        </div>

        {/* Right Sign-in Form */}
        <Card className="md:col-span-7 border-0 rounded-none p-7 md:p-10 shadow-none">
          <div className="mb-6">
            <h1 className="font-display text-2xl font-bold text-[#111613]">Sign in to Q-Vault</h1>
            <p className="mt-1 text-xs text-[#58635B]">
              Enter your account email and password to open your role-scoped portal.
            </p>
          </div>

          {errorMsg && (
            <div className="mb-4">
              <AlertBanner tone="error" message={errorMsg} />
            </div>
          )}

          <form onSubmit={handleSubmit(onSubmit)} className="space-y-4">
            <div>
              <label className="block text-xs font-medium text-[#2F3A33] mb-1.5">Email Address</label>
              <input
                type="email"
                autoComplete="email"
                placeholder="name@qvault.demo"
                className="qv-input"
                {...register('email')}
              />
              {errors.email && <p className="mt-1 text-xs text-[#B91C1C]">{errors.email.message}</p>}
            </div>

            <div>
              <div className="flex items-center justify-between mb-1.5">
                <label className="block text-xs font-medium text-[#2F3A33]">Password</label>
                <Link to="/forgot-password" className="text-xs font-medium text-[#1D4734] hover:underline">
                  Forgot password?
                </Link>
              </div>
              <input
                type="password"
                autoComplete="current-password"
                placeholder="••••••••••••"
                className="qv-input"
                {...register('password')}
              />
              {errors.password && (
                <p className="mt-1 text-xs text-[#B91C1C]">{errors.password.message}</p>
              )}
            </div>

            <Button type="submit" loading={isSubmitting} className="w-full py-2.5">
              <Lock className="h-4 w-4" />
              Authenticate Securely
            </Button>
          </form>

          <div className="mt-6 border-t border-[#E5EAE3] pt-4 text-center text-xs text-[#58635B]">
            New retail customer?{' '}
            <Link to="/register" className="font-semibold text-[#1D4734] hover:underline">
              Open a Q-Vault account
            </Link>
          </div>
        </Card>
      </div>
    </div>
  );
};
