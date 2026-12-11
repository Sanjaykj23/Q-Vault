export type RoleName =
  | 'CUSTOMER'
  | 'BRANCH_TELLER'
  | 'INTERBANK_TREASURY_OFFICER'
  | 'SECURITY_AUDITOR'
  | 'ADMIN';

export interface User {
  id: string;
  email: string;
  full_name: string;
  phone: string;
  status: string;
  email_verified: boolean;
  roles: RoleName[];
  permissions: string[];
  department?: string | null;
  branch?: string | null;
  employee_code?: string | null;
  csrf_token?: string | null;
}

export interface AuthTokenResponse {
  user: User;
  access_token_expires_at: string;
  session_id: string;
  csrf_token: string;
}

export interface SessionSummary {
  id: string;
  created_at: string;
  expires_at: string;
  last_used_at: string;
  revoked_at: string | null;
  device_information: string;
  ip_address: string;
  is_current: boolean;
}

export interface LoginActivityItem {
  action: string;
  outcome: string;
  timestamp: string;
  ip_address: string;
}

export interface Account {
  id: string;
  user_id: string;
  account_number: string;
  masked_account_number: string;
  account_type: 'SAVINGS' | 'CURRENT';
  currency: string;
  balance_paise: number;
  status: string;
  created_at: string;
}

export interface AccountSummaryDashboard {
  total_balance_paise: number;
  currency: string;
  accounts: Account[];
  sent_this_month_paise: number;
  received_this_month_paise: number;
}

export interface LedgerEntry {
  id: string;
  account_id: string;
  entry_type: 'DEBIT' | 'CREDIT';
  amount_paise: number;
  currency: string;
  created_at: string;
}

export interface TransactionItem {
  id: string;
  reference_id: string;
  transaction_type: string;
  status: string;
  direction: 'DEBIT' | 'CREDIT' | 'INTERNAL';
  sender_account_id: string | null;
  sender_masked_account: string | null;
  receiver_account_id: string;
  receiver_masked_account: string;
  amount_paise: number;
  currency: string;
  description: string;
  crypto_envelope_ref: string | null;
  created_at: string;
  completed_at: string | null;
  ledger_entries: LedgerEntry[];
}

export interface PaginatedTransactions {
  items: TransactionItem[];
  total: number;
  page: number;
  page_size: number;
}

export interface TransferPayload {
  sender_account_id?: string;
  receiver_account_number: string;
  amount_paise: number;
  currency: 'INR';
  description: string;
  idempotency_key: string;
  pqc_session_id?: string;
}

export interface TransferReceipt {
  transaction_id: string;
  reference_id: string;
  status: string;
  sender_account_id: string;
  sender_masked_account: string;
  receiver_account_id: string;
  receiver_masked_account: string;
  amount_paise: number;
  currency: string;
  description: string;
  idempotency_key: string | null;
  crypto_envelope_ref: string | null;
  idempotent_replay: boolean;
  created_at: string;
  completed_at: string | null;
}

export interface Beneficiary {
  id: string;
  nickname: string;
  beneficiary_name: string;
  account_number: string;
  masked_account_number: string;
  bank_code: string;
  created_at: string;
}

export interface StatementLineItem {
  date: string;
  reference_id: string;
  description: string;
  debit_paise: number;
  credit_paise: number;
  running_balance_paise: number;
}

export interface StatementData {
  account_id: string;
  customer_name: string;
  masked_account_number: string;
  account_type: string;
  currency: string;
  period_start: string;
  period_end: string;
  opening_balance_paise: number;
  closing_balance_paise: number;
  items: StatementLineItem[];
}

export interface EmployeeProfile {
  id: string;
  full_name: string;
  email: string;
  employee_code: string | null;
  department: string | null;
  branch: string | null;
  roles: RoleName[];
  status: string;
}

export interface EmployeeDashboardData {
  employee: EmployeeProfile;
  unread_messages_count: number;
  active_security_alerts_count: number;
  recent_security_events_count: number;
  total_accounts_count: number;
  total_completed_transfers_count: number;
  pqc_algorithm_suite: string;
}

export interface Conversation {
  id: string;
  title: string;
  conversation_type: 'DIRECT' | 'GROUP' | 'DEPARTMENT';
  department: string | null;
  key_version: number;
  participant_ids: string[];
  participant_names: string[];
  last_message_preview: string | null;
  last_message_at: string | null;
  created_at: string;
}

export interface EmployeeMessage {
  id: string;
  conversation_id: string;
  sender_id: string;
  sender_name: string;
  sender_roles: string[];
  content: string;
  encryption_mode: string;
  key_id: string;
  message_type: string;
  read_by: string[];
  created_at: string;
}

export interface SecurityEventItem {
  id: string;
  event_type: string;
  severity: 'INFO' | 'LOW' | 'MEDIUM' | 'HIGH' | 'CRITICAL';
  actor_user_id: string | null;
  session_id: string | null;
  is_simulation: boolean;
  source_ip: string | null;
  title: string;
  description: string;
  details: Record<string, unknown>;
  created_at: string;
}

export interface SecurityDashboardSummary {
  total_security_events: number;
  failed_auth_attempts: number;
  replay_attempts: number;
  tampered_packets: number;
  invalid_signatures: number;
  mitm_attempts: number;
  active_crypto_sessions: number;
  captured_hndl_packets: number;
  supported_algorithms: string[];
  recent_events: SecurityEventItem[];
  events_by_type: Array<{ event_type: string; count: number }>;
}

export interface SimulatedPacket {
  id: string;
  capture_id: string;
  protocol_version: string;
  sender_label: string;
  receiver_label: string;
  kem_algorithm: string;
  sig_algorithm: string;
  encryption_algorithm: string;
  key_id: string;
  sim_session_id: string;
  message_id: string;
  ciphertext_b64: string;
  ciphertext_size_bytes: number;
  interception_status: string;
  sensitivity_classification: string;
  hndl_assessment: string;
  replayed_count: number;
  tamper_tested: boolean;
  captured_at: string;
  envelope_metadata: {
    nonce_b64?: string;
    associated_data_b64?: string;
    has_ml_dsa_signature?: boolean;
    timestamp?: string;
  };
  security_notice: string;
}

export interface SimulationOutcome {
  simulation_type: string;
  status: string;
  banner: string;
  rejected: boolean;
  reason: string;
  capture_id: string | null;
  event_id: string;
  real_balances_unaffected: boolean;
  details: Record<string, unknown>;
}

export interface AuditLogItem {
  id: string;
  sequence_number: number;
  actor_user_id: string | null;
  action: string;
  resource_type: string;
  resource_id: string | null;
  timestamp: string;
  request_id: string | null;
  outcome: string;
  metadata: Record<string, unknown>;
  prev_hash: string;
  entry_hash: string;
}

export interface PaginatedAuditLogs {
  items: AuditLogItem[];
  total: number;
  page: number;
  page_size: number;
  chain_verification: {
    valid: boolean;
    checked_entries: number;
    total_entries: number;
    broken_at_sequence: number | null;
    checkpoint_hash: string;
    limitation_note: string;
  };
}

export interface CryptoKeyMetadata {
  key_id: string;
  algorithm: string;
  key_type: string;
  provider_type: string;
  key_fingerprint: string;
  public_key_b64: string;
  status: string;
  created_at: string;
  expires_at: string;
  rotated_at: string | null;
  revoked_at: string | null;
}

export interface PQCStatus {
  liboqs_version: string;
  active_provider: string;
  qkd_provider_status: string;
  ml_kem_768_enabled: boolean;
  ml_dsa_65_enabled: boolean;
  browser_pqc_label: string;
  active_kem_key: CryptoKeyMetadata | null;
  active_signing_key: CryptoKeyMetadata | null;
  active_sessions_count: number;
  recent_rotations: CryptoKeyMetadata[];
}

export interface PQCAlgorithmInfo {
  identifier: string;
  nist_standard: string;
  purpose: string;
  security_category: string;
  status: string;
  provider: string;
  parameters: Record<string, unknown>;
}

export interface QuantumEstimate {
  algorithm: string;
  display_name: string;
  category: string;
  mathematical_foundation: string;
  attack_algorithm: string;
  quantum_vulnerability: string;
  logical_qubits: string;
  physical_qubits: string;
  gate_count: string;
  error_correction_assumptions: string;
  runtime_estimate: string;
  breaking_time_summary: string;
  assumptions: string[];
  limitations: string[];
  model_version: string;
  sources: Array<{
    source_id: string;
    title: string;
    authors: string;
    venue: string;
    publication_date: string;
    url: string;
    key_finding: string;
  }>;
}

export interface ArtifactAnalysisResponse {
  detected_format: string;
  detected_algorithm: string;
  byte_length: number;
  bit_length: number;
  quantum_vulnerability: string;
  can_hacker_decrypt_today: boolean;
  can_quantum_computer_decrypt: boolean;
  breaking_time_prediction: string;
  explanation: string;
  estimator_model: QuantumEstimate;
}

export type QKDTrafficPriority = 'ROUTINE' | 'HIGH' | 'CRITICAL';
export type QKDLinkState = 'UP' | 'DEGRADED' | 'DOWN' | 'UNKNOWN';

export interface QKDSystemStatus {
  hardware_kme_configured: boolean;
  provider_status_code: string;
  provider_name: string;
  etsi_standard_target: string;
  simulation_and_test_kme_ready: boolean;
  default_qber_threshold_percent: number;
  critical_key_reserve: number;
  supported_priorities: QKDTrafficPriority[];
  honesty_disclosure: string;
}

export interface BB84SimulateRequest {
  rounds: number;
  test_fraction: number;
  photon_loss_probability: number;
  bit_flip_probability: number;
  eve_interception_probability: number;
  qber_threshold_percent: number;
}

export interface FailoverDecision {
  accept_qkd: boolean;
  mode: string;
  severity: string;
  reason: string;
}

export interface BB84SimulationResponse {
  rounds_requested: number;
  photons_received: number;
  sifted_bits: number;
  disclosed_test_bits: number;
  detected_errors: number;
  sample_sufficient: boolean;
  qber_percent: number | null;
  qber_ci95_lower_percent: number | null;
  qber_ci95_upper_percent: number | null;
  eve_interception_probability: number;
  key_generation_permitted: boolean;
  telemetry_notice: string;
  failover_decision: FailoverDecision;
  event_id: string;
}

export interface HybridHandshakeSimulateRequest {
  priority: QKDTrafficPriority;
  link_state: QKDLinkState;
  eve_interception_probability: number;
  photon_loss_probability: number;
  bit_flip_probability: number;
  rounds: number;
  kme_pool_keys: number;
  qber_threshold_percent: number;
}

export interface ETSIKMETraceStep {
  step: string;
  method: string;
  path: string;
  status_code: number;
  detail: string;
}

export interface HybridHandshakeSimulateResponse {
  mode: string;
  priority: string;
  link_state: string;
  qber_percent: number | null;
  qber_ci95_upper_percent: number | null;
  reason: string;
  pqc_session_id: string;
  derived_key_id: string;
  derived_key_fingerprint: string;
  peer_keys_match: boolean | null;
  kme_pool_before: number;
  kme_pool_after: number;
  etsi_kme_trace: ETSIKMETraceStep[];
  bb84_telemetry: {
    rounds_requested?: number;
    photons_received?: number;
    sifted_bits?: number;
    disclosed_test_bits?: number;
    detected_errors?: number;
    sample_sufficient?: boolean;
    qber_percent?: number | null;
    qber_ci95_lower_percent?: number | null;
    qber_ci95_upper_percent?: number | null;
    key_generation_permitted?: boolean;
  };
  event_id: string;
}
