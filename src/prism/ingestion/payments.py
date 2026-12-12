import csv
import os
import re
from datetime import datetime, timedelta, timezone
from decimal import Decimal

PREAMBLE_LINES = 9

# CSV header -> amount_field (one DB row per non-zero amount; total always kept)
AMOUNT_COLUMNS = {
    "product sales": "product_sales",
    "shipping credits": "shipping_credits",
    "gift wrap credits": "gift_wrap_credits",
    "promotional rebates": "promotional_rebates",
    "sales tax collected": "sales_tax_collected",
    "low value goods": "low_value_goods",
    "selling fees": "selling_fees",
    "fulfilment by amazon fees": "fba_fees",
    "other transaction fees": "other_transaction_fees",
    "other": "other",
    "total": "total",
}

TEXT_COLUMNS = {
    "settlement ID": "settlement_id",
    "type": "transaction_type",
    "order ID": "order_id",
    "sku": "sku",
    "description": "description",
    "marketplace": "marketplace",
    "fulfilment": "fulfillment",
    "order city": "order_city",
    "order state": "order_state",
    "order postal": "order_postal",
    "Transaction status": "transaction_status",
}

# the file mixes full and short month names ("July", "Aug")
MONTHS = {m: i for i, m in enumerate(
    ["jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"], 1)}
DATE_RE = re.compile(r"(\d+) (\w+) (\d{4}) (\d+):(\d+):(\d+) (am|pm) GMT([+-]\d+)")


def blank(value):
    value = value.strip()
    return value or None


def to_decimal(value):
    return Decimal(value.replace(",", ""))  # "-133,756.51"


def parse_date(value):
    """'18 July 2026 6:40:01 am GMT+9' -> UTC datetime."""
    if not value:
        return None
    m = DATE_RE.fullmatch(value.strip())
    if not m:
        raise ValueError(f"bad payments date: {value!r}")
    day, month, year, hour, minute, second, ampm, offset = m.groups()
    hour = int(hour) % 12 + (12 if ampm == "pm" else 0)
    local = datetime(int(year), MONTHS[month[:3].lower()], int(day), hour, int(minute),
                     int(second), tzinfo=timezone(timedelta(hours=int(offset))))
    return local.astimezone(timezone.utc)


def parse_payments(path):
    with open(path, encoding="utf-8-sig", newline="") as f:
        lines = f.readlines()[PREAMBLE_LINES:]
    reader = csv.DictReader(lines)
    for rec in reader:
        base = {col: blank(rec[header]) for header, col in TEXT_COLUMNS.items()}
        base.update(
            source="payment",
            source_file=os.path.basename(path),
            line_number=PREAMBLE_LINES + reader.line_num,
            row_kind="detail",
            quantity=int(rec["quantity"]) if rec["quantity"].strip() else None,
            order_date=parse_date(rec["date/time"]),
            posted_at=parse_date(rec["Transaction Release Date"]),
        )
        for header, field in AMOUNT_COLUMNS.items():
            amount = to_decimal(rec[header])
            if amount != 0 or field == "total":
                yield {**base, "amount_field": field, "amount": amount}
