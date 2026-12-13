import React from 'react';
import { Link } from 'react-router-dom';
import {
  ArrowRight,
  Cpu,
  Database,
  Landmark,
  Lock,
  Radio,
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
    <div className="min-h-screen bg-[#E4E8E3] text-[#111613]">
      {/* Top Navbar */}
      <header className="border-b border-[#CFD7CE] bg-[#F6F8F5]/95 backdrop-blur sticky top-0 z-20">
        <div className="max-w-7xl mx-auto px-6 py-4 flex items-center justify-between">
          <div className="flex items-center gap-3">
            <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-[#1D4734] text-white">
              <ShieldCheck className="h-5 w-5" />
            </div>
            <div>
              <span className="font-display text-xl font-bold tracking-tight text-[#111613]">
                Q-Vault
              </span>
              <span className="ml-2.5 text-xs font-medium text-[#58635B] hidden sm:inline">
                Hybrid Quantum-Safe Banking &amp; Interbank Settlement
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
                  <Button variant="secondary">Sign In</Button>
                </Link>
                <Link to="/register">
                  <Button>Open Account</Button>
                </Link>
              </>
            )}
          </div>
        </div>
      </header>

      {/* Editorial Architectural Hero */}
      <section className="max-w-7xl mx-auto px-6 pt-10 pb-12">
        <div className="rounded-[28px] bg-[#1D4734] text-white p-8 md:p-12 lg:p-14 grid grid-cols-1 lg:grid-cols-12 gap-8 items-center shadow-lg">
          <div className="lg:col-span-7">
            <span className="inline-flex items-center gap-1.5 rounded-full bg-white/12 border border-white/20 px-3 py-1 text-xs font-medium text-[#E4E8E3] mb-5">
              NIST FIPS 203 (ML-KEM-768) · FIPS 204 (ML-DSA-65) · Phase 2 QKD Hybrid
            </span>
            <h1 className="font-display text-3xl sm:text-4xl lg:text-5xl font-bold tracking-tight leading-[1.1]">
              Quantum-Resilient Banking &amp; Double-Entry Settlement Infrastructure
            </h1>
            <p className="mt-5 text-sm sm:text-base text-[#E4E8E3]/85 leading-relaxed max-w-2xl">
              Q-Vault safeguards financial data against{' '}
              <span className="text-[#E09B6B] font-semibold">Harvest Now, Decrypt Later (HNDL)</span>{' '}
              threats by combining NIST-standardized Post-Quantum Cryptography, atomic PostgreSQL
              double-entry accounting, and an isolated QKD + adversary simulation laboratory.
            </p>
            <div className="mt-8 flex flex-wrap gap-3">
              <Link to={isAuthenticated ? portalPath : '/login'}>
                <Button variant="emerald" className="px-6 py-3 text-sm">
                  Access Banking Portal
                  <ArrowRight className="h-4 w-4" />
                </Button>
              </Link>
              <Link to="/register">
                <Button
                  variant="secondary"
                  className="px-6 py-3 text-sm bg-white/10 text-white border-white/25 hover:bg-white/20"
                >
                  Open Customer Account
                </Button>
              </Link>
            </div>
          </div>

          <div className="lg:col-span-5 grid grid-cols-2 gap-3.5">
            <div className="rounded-2xl bg-[#D4C4BA] text-[#111613] p-4">
              <span className="inline-block rounded-full bg-white/80 px-2 py-0.5 text-[10px] font-semibold">
                FIPS 203
              </span>
              <div className="mt-3 font-display text-lg font-bold">ML-KEM-768</div>
              <p className="mt-1 text-[11px] text-[#111613]/75">Module-LWE Key Encapsulation</p>
            </div>
            <div className="rounded-2xl bg-[#CAA9A3] text-[#111613] p-4">
              <span className="inline-block rounded-full bg-white/80 px-2 py-0.5 text-[10px] font-semibold">
                FIPS 204
              </span>
              <div className="mt-3 font-display text-lg font-bold">ML-DSA-65</div>
              <p className="mt-1 text-[11px] text-[#111613]/75">Signed Identity &amp; Transcripts</p>
            </div>
            <div className="rounded-2xl bg-[#E09B6B] text-[#111613] p-4">
              <span className="inline-block rounded-full bg-white/80 px-2 py-0.5 text-[10px] font-semibold">
                LEDGER
              </span>
              <div className="mt-3 font-display text-lg font-bold">Double-Entry</div>
              <p className="mt-1 text-[11px] text-[#111613]/75">Deterministic Atomic Locking</p>
            </div>
            <div className="rounded-2xl bg-[#849FA8] text-[#111613] p-4">
              <span className="inline-block rounded-full bg-white/80 px-2 py-0.5 text-[10px] font-semibold">
                PHASE 2
              </span>
              <div className="mt-3 font-display text-lg font-bold">ETSI QKD 014</div>
              <p className="mt-1 text-[11px] text-[#111613]/75">BB84 + PQC Failover KMS</p>
            </div>
          </div>
        </div>
      </section>

      {/* Architecture & Security Pillars */}
      <section className="max-w-7xl mx-auto px-6 pb-20">
        <div className="flex flex-wrap items-end justify-between gap-4 mb-6">
          <div>
            <Badge tone="emerald">Platform Capabilities</Badge>
            <h2 className="mt-2 font-display text-2xl font-bold text-[#111613]">
              Built for Financial Integrity &amp; Quantum Readiness
            </h2>
          </div>
        </div>

        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-5">
          <Card className="p-6">
            <div className="flex items-center justify-between mb-4">
              <div className="h-10 w-10 rounded-full bg-[#111613] flex items-center justify-center text-white">
                <Lock className="h-4 w-4" />
              </div>
              <Badge tone="slate">liboqs</Badge>
            </div>
            <h3 className="font-display text-base font-semibold text-[#111613]">
              Standardized NIST PQC Suite
            </h3>
            <p className="mt-2 text-xs text-[#58635B] leading-relaxed">
              Backed by liboqs: ML-KEM-768 key encapsulation, ML-DSA-65 transcript authentication,
              HKDF-SHA256 domain-separated keys, and AES-256-GCM envelopes.
            </p>
          </Card>

          <Card className="p-6">
            <div className="flex items-center justify-between mb-4">
              <div className="h-10 w-10 rounded-full bg-[#1D4734] flex items-center justify-center text-white">
                <Database className="h-4 w-4" />
              </div>
              <Badge tone="emerald">PostgreSQL</Badge>
            </div>
            <h3 className="font-display text-base font-semibold text-[#111613]">
              Atomic Double-Entry Ledger
            </h3>
            <p className="mt-2 text-xs text-[#58635B] leading-relaxed">
              Integer-paise INR accounting with deterministic row locking, idempotency enforcement,
              immutable debit/credit postings, and PDF/CSV bank statements.
            </p>
          </Card>

          <Card className="p-6">
            <div className="flex items-center justify-between mb-4">
              <div className="h-10 w-10 rounded-full bg-[#B91C1C] flex items-center justify-center text-white">
                <ShieldAlert className="h-4 w-4" />
              </div>
              <Badge tone="rose">Isolated Lab</Badge>
            </div>
            <h3 className="font-display text-base font-semibold text-[#111613]">
              Live Wiretap &amp; Attack Lab
            </h3>
            <p className="mt-2 text-xs text-[#58635B] leading-relaxed">
              Simulate packet interception, replay attacks, AES-GCM ciphertext tampering, and MITM
              key substitution safely on synthetic data without touching customer balances.
            </p>
          </Card>

          <Card className="p-6">
            <div className="flex items-center justify-between mb-4">
              <div className="h-10 w-10 rounded-full bg-[#E09B6B] flex items-center justify-center text-[#111613]">
                <Cpu className="h-4 w-4" />
              </div>
              <Badge tone="amber">Cited Models</Badge>
            </div>
            <h3 className="font-display text-base font-semibold text-[#111613]">
              Quantum Crack-Time Estimator
            </h3>
            <p className="mt-2 text-xs text-[#58635B] leading-relaxed">
              Compares RSA-2048, ECC P-256, ML-KEM-768, and AES-256-GCM using cited academic
              resource models and inspects captured key/packet formats.
            </p>
          </Card>

          <Card className="p-6">
            <div className="flex items-center justify-between mb-4">
              <div className="h-10 w-10 rounded-full bg-[#849FA8] flex items-center justify-center text-[#111613]">
                <Landmark className="h-4 w-4" />
              </div>
              <Badge tone="blue">RBAC + WS</Badge>
            </div>
            <h3 className="font-display text-base font-semibold text-[#111613]">
              Employee Operations &amp; Chat
            </h3>
            <p className="mt-2 text-xs text-[#58635B] leading-relaxed">
              Role-scoped portals for Branch Tellers, Interbank Treasury Officers, Security Auditors,
              and Admins with WebSocket-backed AES-256-GCM internal messaging.
            </p>
          </Card>

          <Card className="p-6">
            <div className="flex items-center justify-between mb-4">
              <div className="h-10 w-10 rounded-full bg-[#1D4734] flex items-center justify-center text-white">
                <Radio className="h-4 w-4" />
              </div>
              <Badge tone="emerald">Phase 2</Badge>
            </div>
            <h3 className="font-display text-base font-semibold text-[#111613]">
              BB84 QKD &amp; Hybrid KMS Lab
            </h3>
            <p className="mt-2 text-xs text-[#58635B] leading-relaxed">
              Interactive BB84 Eve eavesdropper QBER telemetry, ETSI GS QKD 014 KME pool trace,
              priority key scheduling, and automatic failover to PQC.
            </p>
          </Card>
        </div>
      </section>
    </div>
  );
};
