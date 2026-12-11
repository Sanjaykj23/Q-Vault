import React, { useState } from 'react';
import { Link } from 'react-router-dom';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { KeyRound, Radio, RefreshCw, ShieldCheck } from 'lucide-react';
import { cryptoService } from '../../services/crypto';
import { useAuth } from '../../context/AuthContext';
import { AlertBanner, Badge, Button, Card, CardHeader, Spinner } from '../../components/ui/primitives';
import { extractApiErrorMessage, formatDateTime } from '../../utils/format';

export const PQCStatusPage: React.FC = () => {
  const { hasPermission } = useAuth();
  const queryClient = useQueryClient();
  const [rotMsg, setRotMsg] = useState<string | null>(null);
  const [rotErr, setRotErr] = useState<string | null>(null);

  const statusQuery = useQuery({
    queryKey: ['pqc-status'],
    queryFn: cryptoService.getPqcStatus,
  });

  const algosQuery = useQuery({
    queryKey: ['pqc-algorithms'],
    queryFn: cryptoService.getAlgorithms,
  });

  const rotateMutation = useMutation({
    mutationFn: cryptoService.rotateIdentityKey,
    onSuccess: (k) => {
      setRotErr(null);
      setRotMsg(`Rotated ML-DSA-65 identity key. New active key ID: ${k.key_id}`);
      void queryClient.invalidateQueries({ queryKey: ['pqc-status'] });
    },
    onError: (e) => {
      setRotMsg(null);
      setRotErr(extractApiErrorMessage(e));
    },
  });

  if (statusQuery.isLoading) return <Spinner label="Inspecting liboqs PQC subsystems..." />;
  const status = statusQuery.data;
  if (!status) return null;

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-white">PQC Cryptographic Status &amp; Key Lifecycle</h1>
          <p className="text-xs text-slate-400 mt-1">
            Live NIST FIPS 203/204 module status backed by liboqs {status.liboqs_version}.
          </p>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          <Link to="/auditor/qkd-hybrid">
            <Button variant="secondary">
              <Radio className="h-4 w-4" />
              Open Phase 2 QKD &amp; Hybrid Lab
            </Button>
          </Link>
          {hasPermission('pqc:manage_keys') && (
            <Button onClick={() => rotateMutation.mutate()} loading={rotateMutation.isPending}>
              <RefreshCw className="h-4 w-4" />
              Rotate ML-DSA-65 Identity Key
            </Button>
          )}
        </div>
      </div>

      <AlertBanner tone="info" title="Protocol Boundary Disclosure" message={status.browser_pqc_label} />
      {rotMsg && <AlertBanner tone="success" message={rotMsg} />}
      {rotErr && <AlertBanner tone="error" message={rotErr} />}

      <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
        <Card className="p-5">
          <div className="text-xs text-slate-400">liboqs Engine &amp; Algorithms</div>
          <div className="mt-2 text-lg font-bold text-white">liboqs {status.liboqs_version}</div>
          <div className="mt-2 flex flex-wrap gap-1.5">
            <Badge tone={status.ml_kem_768_enabled ? 'emerald' : 'rose'}>
              ML-KEM-768: {status.ml_kem_768_enabled ? 'ENABLED' : 'OFF'}
            </Badge>
            <Badge tone={status.ml_dsa_65_enabled ? 'emerald' : 'rose'}>
              ML-DSA-65: {status.ml_dsa_65_enabled ? 'ENABLED' : 'OFF'}
            </Badge>
          </div>
        </Card>

        <Card className="p-5">
          <div className="text-xs text-slate-400">Active Key Provider</div>
          <div className="mt-2 text-sm font-semibold text-emerald-300">{status.active_provider}</div>
          <div className="mt-2 text-xs text-slate-400">
            Active PQC Sessions: {status.active_sessions_count}
          </div>
        </Card>

        <Card className="p-5">
          <div className="text-xs text-slate-400">Phase 2 QKD Provider Contract</div>
          <div className="mt-2">
            <Badge tone="amber">{status.qkd_provider_status}</Badge>
          </div>
          <div className="mt-2 text-xs text-slate-400">
            QKD is excluded in Phase 1; PQCProvider serves all keys safely.
          </div>
        </Card>
      </div>

      {status.active_signing_key && (
        <Card>
          <CardHeader
            title="Active Long-Term Identity Signing Key (Public Metadata)"
            subtitle="Private key material is wrapped with PQC_MASTER_KEY outside PostgreSQL"
            action={<KeyRound className="h-4 w-4 text-blue-400" />}
          />
          <div className="p-5 grid grid-cols-1 md:grid-cols-2 gap-3 text-xs">
            <div>
              <span className="text-slate-400">Key ID:</span>{' '}
              <span className="font-mono text-white">{status.active_signing_key.key_id}</span>
            </div>
            <div>
              <span className="text-slate-400">Algorithm:</span>{' '}
              <span className="font-mono text-emerald-300">{status.active_signing_key.algorithm}</span>
            </div>
            <div>
              <span className="text-slate-400">SHA-256 Fingerprint:</span>{' '}
              <span className="font-mono text-slate-200 break-all">
                {status.active_signing_key.key_fingerprint}
              </span>
            </div>
            <div>
              <span className="text-slate-400">Expires At:</span>{' '}
              <span className="text-slate-200">{formatDateTime(status.active_signing_key.expires_at)}</span>
            </div>
          </div>
        </Card>
      )}

      <Card>
        <CardHeader
          title="Standardized Cryptographic Algorithm Registry"
          action={<ShieldCheck className="h-4 w-4 text-emerald-400" />}
        />
        <div className="p-5 overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead className="border-b border-slate-800 text-slate-400 uppercase">
              <tr>
                <th className="py-2 pr-3">Identifier</th>
                <th className="py-2 pr-3">Standard</th>
                <th className="py-2 pr-3">Purpose</th>
                <th className="py-2 pr-3">Security Category</th>
                <th className="py-2">Provider</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-800/70">
              {algosQuery.data?.map((a) => (
                <tr key={a.identifier}>
                  <td className="py-2.5 pr-3 font-mono font-semibold text-white">{a.identifier}</td>
                  <td className="py-2.5 pr-3 text-blue-300">{a.nist_standard}</td>
                  <td className="py-2.5 pr-3 text-slate-300">{a.purpose}</td>
                  <td className="py-2.5 pr-3 text-slate-400">{a.security_category}</td>
                  <td className="py-2.5 text-slate-300">{a.provider}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </Card>
    </div>
  );
};
