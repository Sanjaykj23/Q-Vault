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
    <div className="min-h-screen bg-slate-950 flex flex-col justify-center items-center px-4 py-12">
      <Link to="/" className="mb-6 flex items-center gap-2.5 text-white">
        <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-blue-600/20 border border-blue-500/40 text-blue-400">
          <ShieldCheck className="h-6 w-6" />
        </div>
        <div>
          <div className="text-xl font-bold tracking-tight">Q-Vault</div>
          <div className="text-xs text-slate-400">Quantum-Safe Digital Banking</div>
        </div>
      </Link>

      <Card className="w-full max-w-md p-6 md:p-8">
        <div className="mb-6">
          <h1 className="text-xl font-bold text-white">Sign in to your account</h1>
          <p className="mt-1 text-xs text-slate-400">
            Protected with Argon2id, HttpOnly rotating refresh sessions, and CSRF verification.
          </p>
        </div>

        {errorMsg && (
          <div className="mb-4">
            <AlertBanner tone="error" message={errorMsg} />
          </div>
        )}

        <form onSubmit={handleSubmit(onSubmit)} className="space-y-4">
          <div>
            <label className="block text-xs font-medium text-slate-300 mb-1.5">Email Address</label>
            <input
              type="email"
              autoComplete="email"
              placeholder="name@qvault.demo"
              className="w-full rounded-lg border border-slate-700 bg-slate-950 px-3.5 py-2.5 text-sm text-white placeholder-slate-500 focus:border-blue-500 focus:outline-none"
              {...register('email')}
            />
            {errors.email && <p className="mt-1 text-xs text-rose-400">{errors.email.message}</p>}
          </div>

          <div>
            <div className="flex items-center justify-between mb-1.5">
              <label className="block text-xs font-medium text-slate-300">Password</label>
              <Link to="/forgot-password" className="text-xs text-blue-400 hover:text-blue-300">
                Forgot password?
              </Link>
            </div>
            <input
              type="password"
              autoComplete="current-password"
              placeholder="••••••••••••"
              className="w-full rounded-lg border border-slate-700 bg-slate-950 px-3.5 py-2.5 text-sm text-white placeholder-slate-500 focus:border-blue-500 focus:outline-none"
              {...register('password')}
            />
            {errors.password && (
              <p className="mt-1 text-xs text-rose-400">{errors.password.message}</p>
            )}
          </div>

          <Button type="submit" loading={isSubmitting} className="w-full py-2.5">
            <Lock className="h-4 w-4" />
            Authenticate Securely
          </Button>
        </form>

        <div className="mt-6 border-t border-slate-800 pt-4 text-center text-xs text-slate-400">
          New retail customer?{' '}
          <Link to="/register" className="font-medium text-blue-400 hover:text-blue-300">
            Open a Q-Vault account
          </Link>
        </div>
      </Card>
    </div>
  );
};
