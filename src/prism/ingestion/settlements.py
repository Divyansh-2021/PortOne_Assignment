import csv
import os
from datetime import datetime, timezone

from prism.ingestion.payments import blank, to_decimal

TEXT_COLUMNS = {
    "settlement-id": "settlement_id",
    "transaction-type": "transaction_type",
    "order-id": "order_id",
    "merchant-order-id": "merchant_order_id",
    "adjustment-id": "adjustment_id",
    "shipment-id": "shipment_id",
    "marketplace-name": "marketplace",
    "amount-type": "amount_type",
    "amount-description": "amount_description",
    "fulfillment-id": "fulfillment",
    "sku": "sku",
    "currency": "currency",
}


def parse_date(value):
    """'17.07.2026 07:41:48 UTC' -> UTC datetime."""
    if not value:
        return None
    return datetime.strptime(value, "%d.%m.%Y %H:%M:%S UTC").replace(tzinfo=timezone.utc)


def parse_settlements(path):
    with open(path, encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f, delimiter="\t", quoting=csv.QUOTE_NONE)
        for rec in reader:
            row = {col: blank(rec[header]) for header, col in TEXT_COLUMNS.items()}
            row.update(
                source="settlement",
                source_file=os.path.basename(path),
                line_number=reader.line_num,
                posted_at=parse_date(rec["posted-date-time"]),
            )
            if rec["total-amount"]:  # line 2: the settlement summary row
                row.update(
                    row_kind="settlement_summary",
                    amount_field="total-amount",
                    amount=to_decimal(rec["total-amount"]),
                    settlement_start=parse_date(rec["settlement-start-date"]),
                    settlement_end=parse_date(rec["settlement-end-date"]),
                    deposit_date=parse_date(rec["deposit-date"]),
                )
            else:
                qty = rec["quantity-purchased"]
                row.update(
                    row_kind="detail",
                    amount_field="amount",
                    amount=to_decimal(rec["amount"]),
                    quantity=int(qty) if qty else None,
                )
            yield row
