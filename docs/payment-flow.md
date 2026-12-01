# Payment & Double-Entry Ledger Flow

1. **Validation**: Authenticate caller (`get_auth_context`), check `payments:transfer_own` permission, validate `amount_paise > 0`, `currency == 'INR'`, `sender_account_id != receiver_account_id`, active account statuses, and optional `pqc_session_id`.
2. **Fast Idempotency Check**: Check `idempotency_records` for `(sender_account_id, idempotency_key)` before acquiring locks; return cached receipt (`idempotent_replay=True`) if already `COMPLETED` with matching `request_hash`, or `409 Conflict` if parameters differ.
3. **Deterministic Row Locking**: Lock `sender` and `receiver` `accounts` rows in ascending UUID order using `SELECT ... FOR UPDATE` with `populate_existing=True` **before** inserting `IdempotencyRecord` (preventing both `A<->B` deadlocks and PostgreSQL FK `FOR KEY SHARE` vs `FOR UPDATE` deadlocks).
4. **Double-Entry Finalization**: Insert `Transaction` (`PROCESSING`), insert matching `DEBIT` and `CREDIT` `LedgerEntry` rows, assert `sum(DEBIT) == sum(CREDIT)` via `verify_transaction_ledger_balance()`, update `balance_paise` projections, mark `Transaction` and `IdempotencyRecord` `COMPLETED`, append `AuditLog`, and commit atomically.
