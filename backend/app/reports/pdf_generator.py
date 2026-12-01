"""PDF bank statement generator using ReportLab."""

from __future__ import annotations

import io

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from app.schemas.statement import StatementResponse


def _format_inr(paise: int) -> str:
    sign = "-" if paise < 0 else ""
    abs_p = abs(paise)
    return f"{sign}INR {abs_p // 100:,}.{abs_p % 100:02d}"


def generate_statement_pdf(statement: StatementResponse) -> bytes:
    """Render an institutional-grade PDF bank statement."""
    buf = io.BytesIO()
    doc = SimpleDocTemplate(
        buf,
        pagesize=A4,
        rightMargin=15 * mm,
        leftMargin=15 * mm,
        topMargin=16 * mm,
        bottomMargin=16 * mm,
    )
    styles = getSampleStyleSheet()
    elements = []

    elements.append(Paragraph("<b>Q-Vault — Hybrid Quantum-Safe Digital Banking</b>", styles["Title"]))
    elements.append(Paragraph("Authoritative Double-Entry Account Statement", styles["Heading3"]))
    elements.append(Spacer(1, 6))

    meta_rows = [
        ["Customer Name", statement.customer_name, "Account Number", statement.masked_account_number],
        ["Account Type", statement.account_type, "Currency", statement.currency],
        [
            "Period Start",
            statement.period_start.strftime("%Y-%m-%d %H:%M UTC"),
            "Period End",
            statement.period_end.strftime("%Y-%m-%d %H:%M UTC"),
        ],
        [
            "Opening Balance",
            _format_inr(statement.opening_balance_paise),
            "Closing Balance",
            _format_inr(statement.closing_balance_paise),
        ],
    ]
    meta_table = Table(meta_rows, colWidths=[32 * mm, 58 * mm, 32 * mm, 58 * mm])
    meta_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#F8FAFC")),
                ("TEXTCOLOR", (0, 0), (-1, -1), colors.HexColor("#0F172A")),
                ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
                ("FONTNAME", (2, 0), (2, -1), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, -1), 8.5),
                ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#CBD5E1")),
                ("PADDING", (0, 0), (-1, -1), 5),
            ]
        )
    )
    elements.append(meta_table)
    elements.append(Spacer(1, 12))

    tx_rows = [["Date (UTC)", "Reference", "Description", "Debit", "Credit", "Balance"]]
    if not statement.items:
        tx_rows.append(["-", "-", "No transactions in this period", "-", "-", _format_inr(statement.closing_balance_paise)])
    else:
        for item in statement.items:
            tx_rows.append(
                [
                    item.date.strftime("%Y-%m-%d %H:%M"),
                    item.reference_id,
                    item.description[:32],
                    _format_inr(item.debit_paise) if item.debit_paise else "-",
                    _format_inr(item.credit_paise) if item.credit_paise else "-",
                    _format_inr(item.running_balance_paise),
                ]
            )

    tx_table = Table(tx_rows, colWidths=[28 * mm, 32 * mm, 44 * mm, 25 * mm, 25 * mm, 26 * mm])
    tx_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#0F172A")),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, -1), 8),
                ("ALIGN", (3, 1), (-1, -1), "RIGHT"),
                ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#F1F5F9")]),
                ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#CBD5E1")),
                ("PADDING", (0, 0), (-1, -1), 4),
            ]
        )
    )
    elements.append(tx_table)
    doc.build(elements)
    return buf.getvalue()
