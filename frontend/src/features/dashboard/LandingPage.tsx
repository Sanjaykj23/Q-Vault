import React from 'react';
import { Link } from 'react-router-dom';
import {
  ArrowRight,
  Cpu,
  Database,
  Landmark,
  Lock,
  ShieldAlert,
  ShieldCheck,
} from 'lucide-react';
import { Badge, Button, Card } from '../../components/ui/primitives';
import { useAuth } from '../../context/AuthContext';

export const LandingPage: React.FC = () => {
  const { isAuthenticated, hasRole } = useAuth();

  const portalPath = hasRole('SECURITY_AUDITOR', 'ADMIN')
    ? '/auditor/dashboard'
    : hasRole('BRANCH_TELLER', 'INTERBANK_TREASURY_OFFICER')
      ? '/employee/dashboard'
      : '/dashboard';

  return (
    <div className="min-h-screen bg-slate-950 text-slate-100">
      {/* Top Navbar */}
      <header className="border-b border-slate-800/80 bg-slate-950/90 backdrop-blur sticky top-0 z-20">
        <div className="max-w-7xl mx-auto px-6 py-4 flex items-center justify-between">
          <div className="flex items-center gap-2.5">
            <div className="flex h-9 w-9 items-center justify-center rounded-lg bg-blue-600/20 border border-blue-500/40 text-blue-400">
              <ShieldCheck className="h-5 w-5" />
            </div>
            <div>
              <span className="text-lg font-bold tracking-tight text-white">Q-Vault</span>
              <span className="ml-2 text-xs text-slate-400 hidden sm:inline">
                Hybrid Quantum-Safe Banking Platform
              </span>
            </div>
          </div>
          <div className="flex items-center gap-3">
            {isAuthenticated ? (
              <Link to={portalPath}>
                <Button>
                  Open Portal
                  <ArrowRight className="h-4 w-4" />
                </Button>
              </Link>
            ) : (
              <>
                <Link to="/login">
                  <Button variant="ghost">Sign In</Button>
                </Link>
                <Link to="/register">
                  <Button>Open Account</Button>
                </Link>
              </>
            )}
          </div>
        </div>
      </header>

      {/* Hero Section */}
      <section className="max-w-7xl mx-auto px-6 pt-16 pb-14">
        <div className="max-w-3xl">
          <Badge tone="blue" className="mb-4">
            Phase 1 · NIST FIPS 203 (ML-KEM-768) &amp; FIPS 204 (ML-DSA-65)
          </Badge>
          <h1 className="text-4xl md:text-5xl font-bold tracking-tight text-white leading-tight">
            Quantum-Resilient Digital Banking &amp; Double-Entry Ledger Infrastructure
          </h1>
          <p className="mt-5 text-base md:text-lg text-slate-300 leading-relaxed">
            Q-Vault protects financial payloads against{' '}
            <span className="text-blue-300 font-medium">Harvest Now, Decrypt Later (HNDL)</span>{' '}
            threats by combining standardized Post-Quantum Cryptography, atomic PostgreSQL
            double-entry accounting, and an isolated adversary simulation workbench.
          </p>
          <div className="mt-8 flex flex-wrap gap-3">
            <Link to={isAuthenticated ? portalPath : '/login'}>
              <Button className="px-6 py-3 text-base">
                Access Banking Portal
                <ArrowRight className="h-4 w-4" />
              </Button>
            </Link>
            <Link to="/register">
              <Button variant="secondary" className="px-6 py-3 text-base">
                Register Customer Account
              </Button>
            </Link>
          </div>
        </div>
      </section>

      {/* Architecture & Security Pillars */}
      <section className="max-w-7xl mx-auto px-6 pb-20">
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-5">
          <Card className="p-6">
            <div className="h-10 w-10 rounded-lg bg-blue-500/15 border border-blue-500/30 flex items-center justify-center text-blue-400 mb-4">
              <Lock className="h-5 w-5" />
            </div>
            <h3 className="text-base font-semibold text-white">Standardized NIST PQC Suite</h3>
            <p className="mt-2 text-xs text-slate-400 leading-relaxed">
              Backed by liboqs: ML-KEM-768 key encapsulation, ML-DSA-65 transcript authentication,
              HKDF-SHA256 domain-separated keys, and AES-256-GCM envelopes.
            </p>
          </Card>

          <Card className="p-6">
            <div className="h-10 w-10 rounded-lg bg-emerald-500/15 border border-emerald-500/30 flex items-center justify-center text-emerald-400 mb-4">
              <Database className="h-5 w-5" />
            </div>
            <h3 className="text-base font-semibold text-white">Atomic Double-Entry Ledger</h3>
            <p className="mt-2 text-xs text-slate-400 leading-relaxed">
              Integer-paise INR accounting with deterministic row locking, idempotency enforcement,
              immutable debit/credit postings, and PDF/CSV statements.
            </p>
          </Card>

          <Card className="p-6">
            <div className="h-10 w-10 rounded-lg bg-rose-500/15 border border-rose-500/30 flex items-center justify-center text-rose-400 mb-4">
              <ShieldAlert className="h-5 w-5" />
            </div>
            <h3 className="text-base font-semibold text-white">Isolated Attack &amp; HNDL Lab</h3>
            <p className="mt-2 text-xs text-slate-400 leading-relaxed">
              Simulate packet interception, replay attacks, AES-GCM ciphertext tampering, and MITM
              key substitution safely on synthetic data without touching customer balances.
            </p>
          </Card>

          <Card className="p-6">
            <div className="h-10 w-10 rounded-lg bg-amber-500/15 border border-amber-500/30 flex items-center justify-center text-amber-400 mb-4">
              <Cpu className="h-5 w-5" />
            </div>
            <h3 className="text-base font-semibold text-white">Literature-Backed Quantum Estimator</h3>
            <p className="mt-2 text-xs text-slate-400 leading-relaxed">
              Compares RSA-2048, ECC P-256, ML-KEM-768, and AES-256-GCM using cited academic
              resource models without fabricated crack-time claims.
            </p>
          </Card>

          <Card className="p-6">
            <div className="h-10 w-10 rounded-lg bg-slate-700/40 border border-slate-600/40 flex items-center justify-center text-slate-200 mb-4">
              <Landmark className="h-5 w-5" />
            </div>
            <h3 className="text-base font-semibold text-white">Employee Operations &amp; RBAC</h3>
            <p className="mt-2 text-xs text-slate-400 leading-relaxed">
              Role-scoped portals for Branch Tellers, Interbank Treasury Officers, Security Auditors,
              and Admins with WebSocket-backed AES-256-GCM internal messaging.
            </p>
          </Card>

          <Card className="p-6">
            <div className="h-10 w-10 rounded-lg bg-blue-500/15 border border-blue-500/30 flex items-center justify-center text-blue-400 mb-4">
              <ShieldCheck className="h-5 w-5" />
            </div>
            <h3 className="text-base font-semibold text-white">Phase 2 QKD Contract Ready</h3>
            <p className="mt-2 text-xs text-slate-400 leading-relaxed">
              Abstract KeyProvider interface cleanly separates PQCProvider from the future Phase 2
              ETSI GS QKD 014 QKDProvider without altering banking services.
            </p>
          </Card>
        </div>
      </section>
    </div>
  );
};
