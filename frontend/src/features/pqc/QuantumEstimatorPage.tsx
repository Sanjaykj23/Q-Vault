import React, { useEffect, useState } from 'react';
import { useSearchParams } from 'react-router-dom';
import { useMutation, useQuery } from '@tanstack/react-query';
import { BookOpen, Cpu, ExternalLink, Search, ShieldAlert, ShieldCheck } from 'lucide-react';
import { cryptoService } from '../../services/crypto';
import type { ArtifactAnalysisResponse } from '../../types';
import {
  AlertBanner,
  Badge,
  Button,
  Card,
  CardHeader,
  Spinner,
} from '../../components/ui/primitives';
import { extractApiErrorMessage } from '../../utils/format';

const SAMPLE_RSA_2048_PEM = `-----BEGIN PUBLIC KEY-----
MIIBIjANBgkqhkiG9w0BAQEFAAOCAQ8AMIIBCgKCAQEAu1SU1LfVLPHCozMxH2Mo
4lgOEePzNm0tRgeLezV6ffAt0gunVTLw7onLRnrq0/IzW7yWR7QkrmBL7jTKEn5u
+qKhbwKfBstIs+bMY2Zkp18gnTxKLxoS2tFczGkPLPgizskuemMghRniWaoLcyeh
kd3qqGElvW/VDL5AaWTg0nLVkjRo9z+40RQzuVaE8AkAFmxZzow3x+VJ53Qtwc10
+HG42562oR85+521n3vW93w8j3o3W5K4V1/gX8M4d4R7xW0c7fK5F1r2E2b5Z1v2
8p+u0V0S2b0K9k2o3C4m7F3f9D2c8QIDAQAB
-----END PUBLIC KEY-----`;

const SAMPLE_ECC_P256_PEM = `-----BEGIN PUBLIC KEY-----
MFkwEwYHKoZIzj0CAQYIKoZIzj0DAQcDQgAE1q0kV+8u5J3yJ1Z8P7oV9s7P3L6W
kH1G1j6N7Z2X5M8V1Q4B2M3W6B8K5E4P7R2S1W8C9Y3Z7X4Q2A==
-----END PUBLIC KEY-----`;

export const QuantumEstimatorPage: React.FC = () => {
  const [searchParams] = useSearchParams();
  const initialArtifact = searchParams.get('artifact') ?? '';

  const [selectedAlg, setSelectedAlg] = useState<string>('RSA-2048');
  const [artifactInput, setArtifactInput] = useState<string>(initialArtifact);
  const [analysis, setAnalysis] = useState<ArtifactAnalysisResponse | null>(null);
  const [analysisErr, setAnalysisErr] = useState<string | null>(null);

  const query = useQuery({
    queryKey: ['quantum-estimates'],
    queryFn: cryptoService.getQuantumEstimates,
  });

  const analyzeMutation = useMutation({
    mutationFn: (text: string) => cryptoService.analyzeArtifact(text),
    onSuccess: (res) => {
      setAnalysisErr(null);
      setAnalysis(res);
      if (res.estimator_model?.algorithm) {
        setSelectedAlg(res.estimator_model.algorithm);
      }
    },
    onError: (err) => {
      setAnalysis(null);
      setAnalysisErr(extractApiErrorMessage(err, 'Unable to analyze pasted artifact.'));
    },
  });

  useEffect(() => {
    if (initialArtifact.trim()) {
      analyzeMutation.mutate(initialArtifact.trim());
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [initialArtifact]);

  if (query.isLoading) return <Spinner label="Loading literature-backed quantum models..." />;
  const models = query.data ?? [];
  const active = models.find((m) => m.algorithm === selectedAlg) ?? models[0];

  return (
    <div className="space-y-6">
      <div>
        <h1 className="font-display text-2xl font-bold text-[#111613]">
          Harvest Now, Decrypt Later (HNDL) &amp; Quantum Security Estimator
        </h1>
        <p className="text-xs text-[#58635B] mt-1">
          Paste any encrypted key, Q-Vault capture ID (`WIRE-...` / `PKT-...`), PEM public key, or
          ciphertext to automatically detect the algorithm and predict quantum decryption feasibility.
        </p>
      </div>

      {/* Interactive Pasted Key / Ciphertext Analyzer */}
      <Card className="border-[#1D4734]/35">
        <CardHeader
          title="Paste Encrypted Key / Ciphertext / Capture ID Detector"
          subtitle="Automatically inspects PEM keys (RSA/ECC), Q-Vault key/capture IDs, JSON envelopes, and Base64/Hex blobs"
          action={<Search className="h-4 w-4 text-[#1D4734]" />}
        />
        <div className="p-5 space-y-4">
          <div className="flex flex-wrap gap-2">
            <Button
              type="button"
              variant="secondary"
              className="text-xs py-1.5 px-3"
              onClick={() => {
                setArtifactInput(SAMPLE_RSA_2048_PEM);
                analyzeMutation.mutate(SAMPLE_RSA_2048_PEM);
              }}
            >
              Test Sample RSA-2048 Key
            </Button>
            <Button
              type="button"
              variant="secondary"
              className="text-xs py-1.5 px-3"
              onClick={() => {
                setArtifactInput(SAMPLE_ECC_P256_PEM);
                analyzeMutation.mutate(SAMPLE_ECC_P256_PEM);
              }}
            >
              Test Sample ECC P-256 Key
            </Button>
            <Button
              type="button"
              variant="ghost"
              className="text-xs py-1.5 px-3"
              onClick={() => {
                setArtifactInput('');
                setAnalysis(null);
                setAnalysisErr(null);
              }}
            >
              Clear
            </Button>
          </div>

          <textarea
            rows={4}
            value={artifactInput}
            onChange={(e) => setArtifactInput(e.target.value)}
            placeholder="Paste a WIRE-... or PKT-... capture ID, mldsa-... key ID, Base64 ciphertext, JSON envelope, or -----BEGIN PUBLIC KEY----- PEM..."
            className="qv-input font-mono text-xs"
          />

          <div className="flex items-center gap-3">
            <Button
              type="button"
              loading={analyzeMutation.isPending}
              disabled={!artifactInput.trim()}
              onClick={() => analyzeMutation.mutate(artifactInput)}
            >
              <Cpu className="h-4 w-4" />
              Detect Algorithm &amp; Predict Quantum Crack Time
            </Button>
          </div>

          {analysisErr && <AlertBanner tone="error" message={analysisErr} />}

          {analysis && (
            <div className="rounded-2xl border border-[#DCE3DA] bg-[#F7F8F5] p-5 space-y-3">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div>
                  <div className="text-xs text-[#58635B]">Detected Algorithm &amp; Format</div>
                  <div className="font-display text-lg font-bold text-[#111613] font-mono">
                    {analysis.detected_algorithm}
                  </div>
                  <div className="text-[11px] text-[#58635B]">
                    Format: {analysis.detected_format} · Size: {analysis.byte_length} bytes (
                    {analysis.bit_length} bits)
                  </div>
                </div>
                <Badge tone={analysis.can_quantum_computer_decrypt ? 'rose' : 'emerald'}>
                  {analysis.can_quantum_computer_decrypt
                    ? 'VULNERABLE TO QUANTUM (SHOR)'
                    : 'QUANTUM RESISTANT'}
                </Badge>
              </div>

              <AlertBanner
                tone={analysis.can_quantum_computer_decrypt ? 'warning' : 'success'}
                title="Decryption Time Prediction"
                message={analysis.breaking_time_prediction}
              />

              <p className="text-xs text-[#2F3A33] leading-relaxed">{analysis.explanation}</p>
            </div>
          )}
        </div>
      </Card>

      {/* HNDL Explainer */}
      <Card className="p-5 bg-[#FDF3EC] border-[#E09B6B]/60">
        <div className="flex items-start gap-3">
          <ShieldAlert className="h-5 w-5 text-[#B45309] shrink-0 mt-0.5" />
          <div className="space-y-1.5 text-xs text-[#4A250B] leading-relaxed">
            <div className="font-display text-sm font-semibold text-[#111613]">
              Understanding the Harvest Now, Decrypt Later (HNDL) Threat
            </div>
            <p>
              An adversary captures encrypted financial traffic today, archives the ciphertext, and
              waits for fault-tolerant quantum computers. When sufficient logical qubits become
              available, Shor&apos;s algorithm breaks RSA and ECC key exchanges retroactively, exposing
              long-lived sensitive banking data. Migrating key encapsulation to{' '}
              <span className="text-[#1D4734] font-semibold">ML-KEM-768 (FIPS 203)</span>{' '}
              eliminates Shor-vulnerable key exchange today.
            </p>
          </div>
        </div>
      </Card>

      {/* Algorithm Selector Cards */}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-3">
        {models.map((m) => {
          const isVulnerable = m.quantum_vulnerability.includes('BROKEN');
          const isSelected = m.algorithm === active?.algorithm;
          return (
            <button
              key={m.algorithm}
              type="button"
              onClick={() => setSelectedAlg(m.algorithm)}
              className={`text-left rounded-2xl border p-4 transition-all cursor-pointer ${
                isSelected
                  ? 'border-[#1D4734] bg-[#1D4734] text-white shadow-sm'
                  : 'border-[#D5DDD3] bg-white text-[#111613] hover:bg-[#F7F8F5]'
              }`}
            >
              <div className="flex items-center justify-between gap-2">
                <span className="font-mono text-sm font-bold">{m.algorithm}</span>
                <Badge tone={isVulnerable ? 'rose' : 'emerald'}>
                  {isVulnerable ? 'SHOR VULNERABLE' : 'QUANTUM SAFE'}
                </Badge>
              </div>
              <div className={`mt-1.5 text-xs ${isSelected ? 'text-white/75' : 'text-[#58635B]'}`}>
                {m.category}
              </div>
            </button>
          );
        })}
      </div>

      {active && (
        <Card>
          <CardHeader
            title={active.display_name}
            subtitle={`Model Version: ${active.model_version} · ${active.mathematical_foundation}`}
            action={
              <Badge tone={active.quantum_vulnerability.includes('BROKEN') ? 'rose' : 'emerald'}>
                <Cpu className="h-3.5 w-3.5" />
                {active.quantum_vulnerability}
              </Badge>
            }
          />
          <div className="p-6 space-y-5">
            <AlertBanner
              tone={active.quantum_vulnerability.includes('BROKEN') ? 'warning' : 'success'}
              title="Security Assessment Summary"
              message={active.breaking_time_summary}
            />

            <div className="grid grid-cols-1 md:grid-cols-2 gap-4 text-xs">
              <div className="rounded-xl border border-[#DCE3DA] bg-[#F7F8F5] p-4">
                <div className="text-[#58635B]">Primary Quantum Attack Algorithm</div>
                <div className="font-display text-sm font-semibold text-[#111613] mt-1">
                  {active.attack_algorithm}
                </div>
              </div>
              <div className="rounded-xl border border-[#DCE3DA] bg-[#F7F8F5] p-4">
                <div className="text-[#58635B]">Runtime / Complexity Estimate</div>
                <div className="font-display text-sm font-semibold text-[#111613] mt-1">
                  {active.runtime_estimate}
                </div>
              </div>
              <div className="rounded-xl border border-[#DCE3DA] bg-[#F7F8F5] p-4">
                <div className="text-[#58635B]">Logical &amp; Physical Qubit Estimates</div>
                <div className="text-[#111613] font-medium mt-1">Logical: {active.logical_qubits}</div>
                <div className="text-[#58635B] mt-0.5">Physical: {active.physical_qubits}</div>
              </div>
              <div className="rounded-xl border border-[#DCE3DA] bg-[#F7F8F5] p-4">
                <div className="text-[#58635B]">Gate Count &amp; Error Correction</div>
                <div className="text-[#111613] font-medium mt-1">{active.gate_count}</div>
                <div className="text-[#58635B] mt-0.5">{active.error_correction_assumptions}</div>
              </div>
            </div>

            <div className="grid grid-cols-1 md:grid-cols-2 gap-4 text-xs">
              <div className="rounded-xl border border-[#DCE3DA] bg-white p-4">
                <div className="font-semibold text-[#111613] mb-2 flex items-center gap-1.5">
                  <ShieldCheck className="h-4 w-4 text-[#1D4734]" />
                  Resource Model Assumptions
                </div>
                <ul className="list-disc pl-4 space-y-1 text-[#2F3A33]">
                  {active.assumptions.map((a, i) => (
                    <li key={i}>{a}</li>
                  ))}
                </ul>
              </div>
              <div className="rounded-xl border border-[#DCE3DA] bg-white p-4">
                <div className="font-semibold text-[#111613] mb-2">Scientific Limitations</div>
                <ul className="list-disc pl-4 space-y-1 text-[#2F3A33]">
                  {active.limitations.map((l, i) => (
                    <li key={i}>{l}</li>
                  ))}
                </ul>
              </div>
            </div>

            <div className="border-t border-[#E5EAE3] pt-4">
              <div className="text-xs font-semibold text-[#111613] mb-2 flex items-center gap-1.5">
                <BookOpen className="h-4 w-4 text-[#1D4734]" />
                Cited Literature &amp; Standards Sources
              </div>
              <div className="space-y-2">
                {active.sources.map((src) => (
                  <div
                    key={src.source_id}
                    className="rounded-xl border border-[#DCE3DA] bg-[#F7F8F5] p-3.5 text-xs"
                  >
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <span className="font-semibold text-[#111613]">{src.title}</span>
                      <a
                        href={src.url}
                        target="_blank"
                        rel="noreferrer"
                        className="inline-flex items-center gap-1 font-semibold text-[#1D4734] hover:underline"
                      >
                        Reference <ExternalLink className="h-3 w-3" />
                      </a>
                    </div>
                    <div className="text-[#58635B] mt-0.5">
                      {src.authors} · {src.venue} ({src.publication_date})
                    </div>
                    <p className="text-[#2F3A33] mt-1.5">{src.key_finding}</p>
                  </div>
                ))}
              </div>
            </div>
          </div>
        </Card>
      )}
    </div>
  );
};
