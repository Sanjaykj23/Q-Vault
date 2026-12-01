import React, { useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { useForm } from 'react-hook-form';
import { zodResolver } from '@hookform/resolvers/zod';
import { z } from 'zod';
import { ShieldCheck, UserPlus } from 'lucide-react';
import { authService } from './authService';
import { AlertBanner, Button, Card } from '../../components/ui/primitives';
import { extractApiErrorMessage } from '../../utils/format';

const registerSchema = z.object({
  full_name: z.string().min(2, 'Full name must be at least 2 characters'),
  email: z.string().email('Enter a valid email address'),
  phone: z.string().regex(/^\+?[0-9\s\-()]{10,20}$/, 'Enter a valid 10–15 digit phone number'),
  password: z
    .string()
    .min(10, 'Password must be at least 10 characters')
    .regex(/[A-Z]/, 'Must contain an uppercase letter')
    .regex(/[a-z]/, 'Must contain a lowercase letter')
    .regex(/[0-9]/, 'Must contain a digit')
    .regex(/[^A-Za-z0-9]/, 'Must contain a special character'),
});

type RegisterForm = z.infer<typeof registerSchema>;

export const Register: React.FC = () => {
  const navigate = useNavigate();
  const [errorMsg, setErrorMsg] = useState<string | null>(null);
  const [successMsg, setSuccessMsg] = useState<string | null>(null);

  const {
    register,
    handleSubmit,
    formState: { errors, isSubmitting },
  } = useForm<RegisterForm>({
    resolver: zodResolver(registerSchema),
  });

  const onSubmit = async (values: RegisterForm) => {
    setErrorMsg(null);
    try {
      await authService.register(values);
      setSuccessMsg('Account provisioned with an initial INR Savings account. Redirecting to sign in...');
      window.setTimeout(() => navigate('/login'), 1400);
    } catch (err) {
      setErrorMsg(extractApiErrorMessage(err, 'Registration failed.'));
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
          <div className="text-xs text-slate-400">Customer Onboarding</div>
        </div>
      </Link>

      <Card className="w-full max-w-md p-6 md:p-8">
        <h1 className="text-xl font-bold text-white">Open a Q-Vault Account</h1>
        <p className="mt-1 mb-5 text-xs text-slate-400">
          Atomically provisions your identity, Argon2id credentials, and initial INR Savings account.
        </p>

        {errorMsg && (
          <div className="mb-4">
            <AlertBanner tone="error" message={errorMsg} />
          </div>
        )}
        {successMsg && (
          <div className="mb-4">
            <AlertBanner tone="success" message={successMsg} />
          </div>
        )}

        <form onSubmit={handleSubmit(onSubmit)} className="space-y-4">
          <div>
            <label className="block text-xs font-medium text-slate-300 mb-1">Full Legal Name</label>
            <input
              type="text"
              placeholder="Aarav Mehta"
              className="w-full rounded-lg border border-slate-700 bg-slate-950 px-3.5 py-2.5 text-sm text-white placeholder-slate-500 focus:border-blue-500 focus:outline-none"
              {...register('full_name')}
            />
            {errors.full_name && <p className="mt-1 text-xs text-rose-400">{errors.full_name.message}</p>}
          </div>

          <div>
            <label className="block text-xs font-medium text-slate-300 mb-1">Email Address</label>
            <input
              type="email"
              placeholder="aarav@example.com"
              className="w-full rounded-lg border border-slate-700 bg-slate-950 px-3.5 py-2.5 text-sm text-white placeholder-slate-500 focus:border-blue-500 focus:outline-none"
              {...register('email')}
            />
            {errors.email && <p className="mt-1 text-xs text-rose-400">{errors.email.message}</p>}
          </div>

          <div>
            <label className="block text-xs font-medium text-slate-300 mb-1">Phone Number</label>
            <input
              type="tel"
              placeholder="+919820100099"
              className="w-full rounded-lg border border-slate-700 bg-slate-950 px-3.5 py-2.5 text-sm text-white placeholder-slate-500 focus:border-blue-500 focus:outline-none"
              {...register('phone')}
            />
            {errors.phone && <p className="mt-1 text-xs text-rose-400">{errors.phone.message}</p>}
          </div>

          <div>
            <label className="block text-xs font-medium text-slate-300 mb-1">Password</label>
            <input
              type="password"
              placeholder="Min 10 chars, upper, lower, digit, symbol"
              className="w-full rounded-lg border border-slate-700 bg-slate-950 px-3.5 py-2.5 text-sm text-white placeholder-slate-500 focus:border-blue-500 focus:outline-none"
              {...register('password')}
            />
            {errors.password && <p className="mt-1 text-xs text-rose-400">{errors.password.message}</p>}
          </div>

          <Button type="submit" loading={isSubmitting} className="w-full py-2.5">
            <UserPlus className="h-4 w-4" />
            Create Customer Account
          </Button>
        </form>

        <div className="mt-5 border-t border-slate-800 pt-4 text-center text-xs text-slate-400">
          Already registered?{' '}
          <Link to="/login" className="font-medium text-blue-400 hover:text-blue-300">
            Sign in
          </Link>
        </div>
      </Card>
    </div>
  );
};
