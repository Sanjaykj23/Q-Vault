"""CSV bank statement generator."""

from __future__ import annotations

import csv
import io

from app.schemas.statement import StatementResponse


def _format_inr(paise: int) -> str:
    sign = "-" if paise < 0 else ""
    abs_p = abs(paise)
    return f"{sign}{abs_p // 100}.{abs_p % 100:02d}"


def generate_statement_csv(statement: StatementResponse) -> bytes:
    """Generate RFC-4180 CSV statement bytes from StatementResponse."""
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(["Q-Vault Digital Banking Statement"])
    writer.writerow(["Customer Name", statement.customer_name])
    writer.writerow(["Account Number", statement.masked_account_number])
    writer.writerow(["Account Type", statement.account_type])
    writer.writerow(["Currency", statement.currency])
    writer.writerow(["Period Start (UTC)", statement.period_start.isoformat()])
    writer.writerow(["Period End (UTC)", statement.period_end.isoformat()])
    writer.writerow(["Opening Balance (INR)", _format_inr(statement.opening_balance_paise)])
    writer.writerow(["Closing Balance (INR)", _format_inr(statement.closing_balance_paise)])
    writer.writerow([])
    writer.writerow(
        [
            "Transaction Date (UTC)",
            "Reference ID",
            "Description",
            "Debit (INR)",
            "Credit (INR)",
            "Running Balance (INR)",
        ]
    )
    for item in statement.items:
        writer.writerow(
            [
                item.date.isoformat(),
                item.reference_id,
                item.description,
                _format_inr(item.debit_paise) if item.debit_paise else "",
                _format_inr(item.credit_paise) if item.credit_paise else "",
                _format_inr(item.running_balance_paise),
            ]
        )
    return buf.getvalue().encode("utf-8")
