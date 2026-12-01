# Authentication & Session Design

1. **Password Security**: `Argon2id` (`65536 KiB`, `time_cost=3`, `parallelism=4`) with policy enforcement (`>= 10` chars, upper, lower, digit, symbol).
2. **Access Tokens**: Short-lived (10-minute) `ES256` signed JWTs carrying minimal claims (`sub`, `sid`, `iss`, `aud`, `iat`, `exp`, `jti`, `token_type`). Never contain balances or PII; `"none"` algorithm is explicitly rejected.
3. **Opaque Refresh Tokens**: 48-byte CSPRNG tokens stored solely as keyed HMAC-SHA256 digests (`refresh_tokens.token_hash`), scoped to a `token_family_id` and `AuthSession`.
4. **HttpOnly Cookie Transport**: Tokens are delivered via `HttpOnly` cookies (never `localStorage`), paired with `qvault_csrf_token` + `X-CSRF-Token` validation and `GET /api/v1/auth/me` session bootstrap.
5. **Reuse Detection**: Replaying a previously rotated refresh token immediately revokes every token in `token_family_id` and sets `sessions.revoked_at`, logging a `HIGH` `SecurityEvent`.
