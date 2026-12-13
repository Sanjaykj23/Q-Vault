import React from 'react';
import { Link } from 'react-router-dom';
import { KeyRound, ShieldCheck } from 'lucide-react';
import { AlertBanner, Card } from '../../components/ui/primitives';

export const ForgotPassword: React.FC = () => {
  return (
    <div className="min-h-screen bg-[#E4E8E3] flex flex-col justify-center items-center px-4 py-12">
      <Link to="/" className="mb-6 flex items-center gap-2.5 text-[#111613]">
        <div className="flex h-9 w-9 items-center justify-center rounded-xl bg-[#1D4734] text-white">
          <ShieldCheck className="h-5 w-5" />
        </div>
        <span className="font-display text-xl font-bold">Q-Vault</span>
      </Link>
      <Card className="w-full max-w-md p-6 md:p-8 space-y-4">
        <div className="flex items-center gap-2 text-[#111613]">
          <KeyRound className="h-5 w-5 text-[#1D4734]" />
          <h1 className="font-display text-lg font-bold">Password Recovery Protocol</h1>
        </div>
        <AlertBanner
          tone="info"
          title="Institutional Verification Required"
          message="For security in Phase 1 local environments, password resets require an authenticated session via Security Settings or administrator verification so attackers cannot enumerate or hijack accounts via unauthenticated email links."
        />
        <div className="pt-2 flex justify-between text-xs">
          <Link to="/login" className="text-[#1D4734] hover:underline font-semibold">
            Back to Sign In
          </Link>
          <Link to="/register" className="text-[#58635B] hover:text-[#111613]">
            Create New Account
          </Link>
        </div>
      </Card>
    </div>
  );
};
