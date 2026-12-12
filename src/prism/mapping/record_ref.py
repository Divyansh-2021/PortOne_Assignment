import re
from datetime import timezone

TOKENS = {
    "payment": {"txn_ref", "sku", "date", "settlement_id", "description"},
    "settlement": {"txn_ref", "sku", "date", "settlement_id", "shipment_id", "merchant_order_id"},
}


def token_value(token, row):
    if token == "txn_ref":
        if row["source"] == "settlement":
            return row["order_id"] or row["adjustment_id"]
        return row["order_id"]
    if token == "date":  # release / posted date in UTC, never the order date
        posted = row["posted_at"]
        return posted.astimezone(timezone.utc).strftime("%Y-%m-%d") if posted else None
    return row[token]


def build_record_ref(template, row, warn):
    """'txn_ref+sku+date' -> '249-...+BDPRM004WAEN1A+2026-07-17'. Non-tokens are literals."""
    if template is None:
        return None
    parts = []
    for part in template.split("+"):
        if part in TOKENS[row["source"]]:
            value = token_value(part, row)
            if value is None:
                warn("EMPTY_TOKEN", part)
            parts.append(value or "")
        else:
            if re.fullmatch(r"[a-z_]+", part):  # looks like a token, but isn't one
                warn("UNKNOWN_TOKEN", part)
            parts.append(part)
    return "+".join(parts)
