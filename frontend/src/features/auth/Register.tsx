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
    <div className="min-h-screen bg-[#E4E8E3] flex flex-col justify-center items-center px-4 py-12">
      <div className="w-full max-w-4xl grid grid-cols-1 md:grid-cols-12 rounded-[28px] overflow-hidden shadow-xl border border-[#CFD7CE] bg-white">
        <div className="md:col-span-5 bg-[#1D4734] text-white p-8 flex flex-col justify-between">
          <div>
            <Link to="/" className="inline-flex items-center gap-2.5 text-white">
              <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-[#E09B6B] text-[#111613]">
                <ShieldCheck className="h-5 w-5" />
              </div>
              <div>
                <div className="font-display text-xl font-bold tracking-tight">Q-Vault</div>
                <div className="text-[11px] text-white/70">Customer Onboarding</div>
              </div>
            </Link>

            <h2 className="mt-8 font-display text-2xl font-bold leading-snug">
              Open a Quantum-Safe Savings Account
            </h2>
            <p className="mt-3 text-xs text-white/75 leading-relaxed">
              Registration atomically provisions your identity, Argon2id credentials, and initial
              INR Savings account inside a single PostgreSQL transaction.
            </p>
          </div>

          <div className="mt-8 rounded-xl bg-white/10 border border-white/15 p-3 text-[11px] text-white/75">
            Backed by integer-paise double-entry accounting and hash-chained audit logging.
          </div>
        </div>

        <Card className="md:col-span-7 border-0 rounded-none p-7 md:p-10 shadow-none">
          <h1 className="font-display text-2xl font-bold text-[#111613]">Create Customer Account</h1>
          <p className="mt-1 mb-5 text-xs text-[#58635B]">
            Complete your identity details to provision your Q-Vault account.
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
              <label className="block text-xs font-medium text-[#2F3A33] mb-1">Full Legal Name</label>
              <input type="text" placeholder="Aarav Mehta" className="qv-input" {...register('full_name')} />
              {errors.full_name && <p className="mt-1 text-xs text-[#B91C1C]">{errors.full_name.message}</p>}
            </div>

            <div>
              <label className="block text-xs font-medium text-[#2F3A33] mb-1">Email Address</label>
              <input
                type="email"
                placeholder="aarav@example.com"
                className="qv-input"
                {...register('email')}
              />
              {errors.email && <p className="mt-1 text-xs text-[#B91C1C]">{errors.email.message}</p>}
            </div>

            <div>
              <label className="block text-xs font-medium text-[#2F3A33] mb-1">Phone Number</label>
              <input
                type="tel"
                placeholder="+919820100099"
                className="qv-input"
                {...register('phone')}
              />
              {errors.phone && <p className="mt-1 text-xs text-[#B91C1C]">{errors.phone.message}</p>}
            </div>

            <div>
              <label className="block text-xs font-medium text-[#2F3A33] mb-1">Password</label>
              <input
                type="password"
                placeholder="Min 10 chars, upper, lower, digit, symbol"
                className="qv-input"
                {...register('password')}
              />
              {errors.password && <p className="mt-1 text-xs text-[#B91C1C]">{errors.password.message}</p>}
            </div>

            <Button type="submit" loading={isSubmitting} className="w-full py-2.5">
              <UserPlus className="h-4 w-4" />
              Create Customer Account
            </Button>
          </form>

          <div className="mt-5 border-t border-[#E5EAE3] pt-4 text-center text-xs text-[#58635B]">
            Already registered?{' '}
            <Link to="/login" className="font-semibold text-[#1D4734] hover:underline">
              Sign in
            </Link>
          </div>
        </Card>
      </div>
    </div>
  );
};
