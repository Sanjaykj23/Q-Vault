import React from 'react';
import { Link } from 'react-router-dom';
import { KeyRound, ShieldCheck } from 'lucide-react';
import { AlertBanner, Card } from '../../components/ui/primitives';

export const ForgotPassword: React.FC = () => {
  return (
    <div className="min-h-screen bg-slate-950 flex flex-col justify-center items-center px-4 py-12">
      <Link to="/" className="mb-6 flex items-center gap-2.5 text-white">
        <ShieldCheck className="h-7 w-7 text-blue-400" />
        <span className="text-xl font-bold">Q-Vault</span>
      </Link>
      <Card className="w-full max-w-md p-6 md:p-8 space-y-4">
        <div className="flex items-center gap-2 text-slate-100">
          <KeyRound className="h-5 w-5 text-blue-400" />
          <h1 className="text-lg font-bold">Password Recovery Protocol</h1>
        </div>
        <AlertBanner
          tone="info"
          title="Institutional Verification Required"
          message="For security in Phase 1 local environments, password resets require an authenticated session via Security Settings or administrator verification so attackers cannot enumerate or hijack accounts via unauthenticated email links."
        />
        <div className="pt-2 flex justify-between text-xs">
          <Link to="/login" className="text-blue-400 hover:text-blue-300 font-medium">
            Back to Sign In
          </Link>
          <Link to="/register" className="text-slate-400 hover:text-slate-200">
            Create New Account
          </Link>
        </div>
      </Card>
    </div>
  );
};
