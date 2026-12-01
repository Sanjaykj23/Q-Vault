# API Documentation (`/api/v1`)

Interactive OpenAPI documentation is served automatically by FastAPI at `/docs` and `/redoc`.

## Endpoints Summary
- **Health**: `GET /health`, `GET /ready`
- **Authentication**: `POST /api/v1/auth/register`, `POST /api/v1/auth/login`, `POST /api/v1/auth/refresh`, `POST /api/v1/auth/logout`, `POST /api/v1/auth/logout-all`, `GET /api/v1/auth/me`, `GET /api/v1/auth/sessions`, `DELETE /api/v1/auth/sessions/{session_id}`, `GET /api/v1/auth/login-activity`, `POST /api/v1/auth/change-password`
- **Users**: `GET /api/v1/users/me`, `PATCH /api/v1/users/me`
- **Accounts & Statements**: `GET /api/v1/accounts`, `POST /api/v1/accounts`, `GET /api/v1/accounts/summary`, `GET /api/v1/accounts/{account_id}`, `GET /api/v1/accounts/{account_id}/balance`, `GET /api/v1/accounts/{account_id}/transactions`, `GET /api/v1/accounts/{account_id}/statement?format=pdf|csv|json`
- **Payments & Transactions**: `POST /api/v1/payments/transfer`, `GET /api/v1/payments/history`, `GET /api/v1/payments/{payment_id}`, `GET /api/v1/transactions/{transaction_id}`
- **Beneficiaries**: `GET /api/v1/beneficiaries`, `POST /api/v1/beneficiaries`, `DELETE /api/v1/beneficiaries/{beneficiary_id}`
- **Employees & Messaging**: `GET /api/v1/employees`, `GET /api/v1/employees/me`, `GET /api/v1/employees/dashboard`, `GET /api/v1/employees/treasury/overview`, `GET /api/v1/messages`, `POST /api/v1/messages/conversations`, `POST /api/v1/messages`, `GET /api/v1/messages/{conversation_id}`, `WS /ws/messages`
- **Security & Simulations**: `GET /api/v1/security/summary`, `GET /api/v1/security/events`, `GET /api/v1/security/packets`, `GET /api/v1/security/audit-logs`, `GET /api/v1/audit/logs`, `POST /api/v1/security/simulate/interception`, `POST /api/v1/security/simulate/replay`, `POST /api/v1/security/simulate/tampering`, `POST /api/v1/security/simulate/mitm`, `WS /ws/security`
- **PQC & Quantum Estimator**: `GET /api/v1/pqc/status`, `GET /api/v1/pqc/algorithms`, `GET /api/v1/pqc/keys/public`, `POST /api/v1/pqc/keys/rotate`, `POST /api/v1/pqc/handshake/initiate`, `POST /api/v1/pqc/handshake/complete`, `POST /api/v1/pqc/envelopes/verify`, `GET /api/v1/quantum/estimates`, `GET /api/v1/quantum/estimates/{algorithm}`
