import React, { useState } from 'react';
import { Link } from 'react-router-dom';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { Cpu, KeyRound, Radio, RefreshCw, ShieldCheck } from 'lucide-react';
import { cryptoService } from '../../services/crypto';
import { useAuth } from '../../context/AuthContext';
import {
  AlertBanner,
  Badge,
  Button,
  Card,
  CardHeader,
  Spinner,
  StatTile,
} from '../../components/ui/primitives';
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
          <h1 className="font-display text-2xl font-bold text-[#111613]">
            PQC Cryptographic Status &amp; Key Lifecycle
          </h1>
          <p className="text-xs text-[#58635B] mt-1">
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
        <StatTile
          tone="sand"
          tag={status.ml_kem_768_enabled && status.ml_dsa_65_enabled ? 'NIST FIPS 203/204' : 'DEGRADED'}
          label="liboqs Engine"
          value={`liboqs ${status.liboqs_version}`}
          sublabel={`ML-KEM-768: ${status.ml_kem_768_enabled ? 'ON' : 'OFF'} · ML-DSA-65: ${status.ml_dsa_65_enabled ? 'ON' : 'OFF'}`}
          icon={<Cpu className="h-4 w-4" />}
        />
        <StatTile
          tone="teal"
          tag={`${status.active_sessions_count} Sessions`}
          label="Active Key Provider"
          value={status.active_provider}
          sublabel="Standardized Post-Quantum key manager"
          icon={<KeyRound className="h-4 w-4" />}
        />
        <StatTile
          tone="copper"
          tag="PHASE 2 CONTRACT"
          label="QKD Provider Status"
          value={status.qkd_provider_status}
          sublabel="Hardware KME placeholder unless configured"
          icon={<Radio className="h-4 w-4" />}
        />
      </div>

      {status.active_signing_key && (
        <Card>
          <CardHeader
            title="Active Long-Term Identity Signing Key (Public Metadata)"
            subtitle="Private key material is wrapped with PQC_MASTER_KEY outside PostgreSQL"
            action={<KeyRound className="h-4 w-4 text-[#1D4734]" />}
          />
          <div className="p-5 grid grid-cols-1 md:grid-cols-2 gap-3 text-xs">
            <div>
              <span className="text-[#58635B]">Key ID:</span>{' '}
              <span className="font-mono font-semibold text-[#111613]">
                {status.active_signing_key.key_id}
              </span>
            </div>
            <div>
              <span className="text-[#58635B]">Algorithm:</span>{' '}
              <span className="font-mono font-semibold text-[#1D4734]">
                {status.active_signing_key.algorithm}
              </span>
            </div>
            <div>
              <span className="text-[#58635B]">SHA-256 Fingerprint:</span>{' '}
              <span className="font-mono text-[#111613] break-all">
                {status.active_signing_key.key_fingerprint}
              </span>
            </div>
            <div>
              <span className="text-[#58635B]">Expires At:</span>{' '}
              <span className="text-[#111613]">
                {formatDateTime(status.active_signing_key.expires_at)}
              </span>
            </div>
          </div>
        </Card>
      )}

      <Card>
        <CardHeader
          title="Standardized Cryptographic Algorithm Registry"
          action={<ShieldCheck className="h-4 w-4 text-[#1D4734]" />}
        />
        <div className="p-5 overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead className="border-b border-[#E5EAE3] text-[#58635B] uppercase">
              <tr>
                <th className="py-2.5 pr-3">Identifier</th>
                <th className="py-2.5 pr-3">Standard</th>
                <th className="py-2.5 pr-3">Purpose</th>
                <th className="py-2.5 pr-3">Security Category</th>
                <th className="py-2.5">Provider</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-[#EEF2ED]">
              {algosQuery.data?.map((a) => (
                <tr key={a.identifier} className="hover:bg-[#F7F8F5]">
                  <td className="py-2.5 pr-3 font-mono font-semibold text-[#111613]">
                    {a.identifier}
                  </td>
                  <td className="py-2.5 pr-3">
                    <Badge tone="blue">{a.nist_standard}</Badge>
                  </td>
                  <td className="py-2.5 pr-3 text-[#2F3A33]">{a.purpose}</td>
                  <td className="py-2.5 pr-3 text-[#58635B]">{a.security_category}</td>
                  <td className="py-2.5 text-[#2F3A33]">{a.provider}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </Card>
    </div>
  );
};
