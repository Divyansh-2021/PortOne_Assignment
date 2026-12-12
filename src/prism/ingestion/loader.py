COLUMNS = [
    "source", "source_file", "line_number", "row_kind", "settlement_id",
    "transaction_type", "description", "amount_type", "amount_description",
    "amount_field", "amount", "order_id", "merchant_order_id", "adjustment_id",
    "shipment_id", "sku", "quantity", "posted_at", "order_date", "transaction_status",
    "marketplace", "fulfillment", "order_city", "order_state", "order_postal",
    "currency", "settlement_start", "settlement_end", "deposit_date",
    "payment_rule_id", "settlement_rule_id", "record_ref", "summary_field",
]


def copy_rows(cur, rows):
    count = 0
    with cur.copy(f"COPY amazon_transactions ({', '.join(COLUMNS)}) FROM STDIN") as copy:
        for row in rows:
            copy.write_row([row.get(c) for c in COLUMNS])
            count += 1
    return count


### I am defining some sanity checks, these run after Loading is complete 

def run_checks(cur):
    cur.execute("""
        SELECT SUM(amount) FILTER (WHERE row_kind = 'detail'),
               SUM(amount) FILTER (WHERE row_kind = 'settlement_summary')
        FROM amazon_transactions WHERE source = 'settlement'""")
    detail, total = cur.fetchone()
    print(f"[1] settlement detail sum {detail} vs summary {total}: "
          f"{'OK' if detail == total else 'MISMATCH'}")

    cur.execute("""
        SELECT COUNT(*) FROM (
            SELECT line_number FROM amazon_transactions WHERE source = 'payment'
            GROUP BY line_number
            HAVING COALESCE(SUM(amount) FILTER (WHERE amount_field <> 'total'), 0)
                <> SUM(amount) FILTER (WHERE amount_field = 'total')) bad""")
    bad = cur.fetchone()[0]
    print(f"[2] payment lines where components != total: {bad} {'OK' if bad == 0 else 'MISMATCH'}")

    print("[3] rows per source / settlement_id / status:")
    cur.execute("""
        SELECT source, settlement_id, transaction_status, COUNT(*)
        FROM amazon_transactions GROUP BY 1, 2, 3 ORDER BY 1, 2, 3""")
    for source, sid, status, n in cur.fetchall():
        print(f"    {source:<11} {sid:<13} {status or '-':<9} {n:>7}")
