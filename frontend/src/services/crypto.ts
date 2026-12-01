import { apiClient } from './api';
import type {
  ArtifactAnalysisResponse,
  CryptoKeyMetadata,
  PQCAlgorithmInfo,
  PQCStatus,
  QuantumEstimate,
} from '../types';

export const cryptoService = {
  async getPqcStatus(): Promise<PQCStatus> {
    const res = await apiClient.get<PQCStatus>('/pqc/status');
    return res.data;
  },

  async getAlgorithms(): Promise<PQCAlgorithmInfo[]> {
    const res = await apiClient.get<PQCAlgorithmInfo[]>('/pqc/algorithms');
    return res.data;
  },

  async getPublicIdentityKey(): Promise<CryptoKeyMetadata> {
    const res = await apiClient.get<CryptoKeyMetadata>('/pqc/keys/public');
    return res.data;
  },

  async rotateIdentityKey(): Promise<CryptoKeyMetadata> {
    const res = await apiClient.post<CryptoKeyMetadata>('/pqc/keys/rotate');
    return res.data;
  },

  async getQuantumEstimates(): Promise<QuantumEstimate[]> {
    const res = await apiClient.get<QuantumEstimate[]>('/quantum/estimates');
    return res.data;
  },

  async getQuantumEstimateByAlgorithm(algorithm: string): Promise<QuantumEstimate> {
    const res = await apiClient.get<QuantumEstimate>(`/quantum/estimates/${algorithm}`);
    return res.data;
  },

  async analyzeArtifact(artifact: string): Promise<ArtifactAnalysisResponse> {
    const res = await apiClient.post<ArtifactAnalysisResponse>('/quantum/analyze', { artifact });
    return res.data;
  },
};
