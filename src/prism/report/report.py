from pathlib import Path

from openpyxl import Workbook
from openpyxl.cell import WriteOnlyCell
from openpyxl.styles import Font

# Summary sheet layout, copied from amazon_sample_output_report.xlsx: (line, summary_field).
# None = no config rule routes anything to that line, so it is always 0.
SECTIONS = [
    ("Sales", [
        ("Product Charges", "sales_product_charges"),
        ("Tax", "sales_tax"),
        ("Shipping", "sales_shipping"),
        ("Amazon fees", "sales_amazon_fees"),
        ("Inventory Reimbursements", "sales_inventory_reimbursements"),
        ("Cross-account Debt Adjustment", None),
        ("Other", "sales_other"),
        ("FBA Fees", None),
        ("Micro Deposit (Failed)", None)]),
    ("Refunds", [
        ("Refund expenses", "refunded_expenses"),
        ("Refunded sales", "refunded_sales")]),
    ("Expenses", [
        ("Promo rebates", "expenses_promotional_rebates"),
        ("FBA fees", "expenses_fba_fees"),
        ("Cost of Advertising", "expenses_cost_of_advertising"),
        ("Shipping Charges", None),
        ("Amazon fees", "expenses_amazon_fees"),
        ("Reversed Reimbursements", "expenses_reversed_reimbursements"),
        ("Cross-account Debt Adjustment", None),
        ("Other", "expenses_other"),
        ("Micro Deposit", None)]),
]
PAID_TO_AMAZON = "paid_to_amazon"

# Consolidated sheet: one amount column per summary field that has a Summary line.
LINES = [(f"{section}: {label}", field)
         for section, lines in SECTIONS for label, field in lines if field]
LINES.append(("Paid To Amazon", PAID_TO_AMAZON))

# Net amount of a side: payments 'total' rows (one per line), all settlement detail rows.
NET = {"payment": "amount_field = 'total'", "settlement": "TRUE"}
DESCRIPTION = {"payment": "description",
               "settlement": "amount_type || ' / ' || amount_description"}
SIDE_COLUMNS = ["settlement id", "transaction type", "description / amount type",
                "order id", "sku", "posted date", "Total"]


def side_rows(cur, source):
    """Per record_ref: audit columns, net total, one amount per Summary line."""
    sums = ", ".join(f"SUM(amount) FILTER (WHERE summary_field = '{f}')" for _, f in LINES)
    cur.execute(f"""
        SELECT record_ref,
               string_agg(DISTINCT settlement_id, ', '),
               string_agg(DISTINCT transaction_type, ', '),
               string_agg(DISTINCT {DESCRIPTION[source]}, ' | '),
               MIN(order_id), MIN(sku), MIN(posted_at)::date,
               SUM(amount) FILTER (WHERE {NET[source]}),
               {sums}
        FROM amazon_transactions
        WHERE source = '{source}' AND row_kind = 'detail' AND record_ref IS NOT NULL
        GROUP BY record_ref""")
    rows = {}
    for ref, *values in cur.fetchall():
        net, lines = values[6], values[7:]
        not_on_summary = (net or 0) - sum(v or 0 for v in lines)
        rows[ref] = values + [not_on_summary]
    return rows


def write_summary(ws, cur):
    # totals[(source, field)] = (sum of all rows, sum of unreconciled rows)
    cur.execute("""
        SELECT t.source, t.summary_field,
               SUM(t.amount),
               COALESCE(SUM(t.amount) FILTER (WHERE r.status <> 'reconciled'), 0)
        FROM amazon_transactions t LEFT JOIN reconciliation r USING (record_ref)
        WHERE t.summary_field IS NOT NULL GROUP BY 1, 2""")
    totals = {(source, field): (amount, unreconciled)
              for source, field, amount, unreconciled in cur.fetchall()}

    def total(source, fields, i):   # i = 0: all rows, 1: unreconciled rows
        return sum(totals.get((source, f), (0, 0))[i] for f in fields)
    cur.execute(f"""
        SELECT SUM(amount) FILTER (WHERE source = 'payment' AND {NET['payment']}),
               SUM(amount) FILTER (WHERE source = 'settlement'),
               COALESCE(SUM(amount) FILTER (WHERE source = 'payment' AND {NET['payment']}
                                            AND r.status <> 'reconciled'), 0),
               COALESCE(SUM(amount) FILTER (WHERE source = 'settlement'
                                            AND r.status <> 'reconciled'), 0)
        FROM amazon_transactions t LEFT JOIN reconciliation r USING (record_ref)
        WHERE row_kind = 'detail'""")
    net = cur.fetchone()

    def line(label, fields, bold=False):
        p, s = total("payment", fields, 0), total("settlement", fields, 0)
        pu, su = total("payment", fields, 1), total("settlement", fields, 1)
        cells = ["", label, p, s, p - s, pu, su]
        if bold:
            cells = [cell(ws, v, bold=True) for v in cells]
        ws.append(cells)
        return [p, s, pu, su]

    ws.append(["", "", "Payments", "Settlements", "Payments - Settlements",
               "Payments (Unreconciled)", "Settlements (Unreconciled)"])
    ws.append([])
    on_summary = [0, 0, 0, 0]
    for section, lines in SECTIONS:
        fields = [f for _, f in lines if f]
        subtotal = line(section, fields, bold=True)
        on_summary = [a + b for a, b in zip(on_summary, subtotal)]
        for label, field in lines:
            line(label, [field])
        ws.append([])
    paid = line("Paid To Amazon", [PAID_TO_AMAZON], bold=True)
    on_summary = [a + b for a, b in zip(on_summary, paid)]
    ws.append([])
    # Check rows: what the lines above don't cover, and the net of all records.
    rest = [n - o for n, o in zip(net, on_summary)]
    ws.append(["", "Not on Summary (unmapped or no Summary line)",
               rest[0], rest[1], rest[0] - rest[1], rest[2], rest[3]])
    ws.append(["", "Net of all records", net[0], net[1], net[0] - net[1], net[2], net[3]])


def write_consolidated(ws, cur):
    pay, settle = side_rows(cur, "payment"), side_rows(cur, "settlement")
    amounts = ["Total"] + [label for label, _ in LINES] + ["Not on Summary"]
    side = SIDE_COLUMNS + amounts[1:]
    width = len(side)
    ws.append([cell(ws, v, bold=True) for v in
               ["", ""] + ["Payment Report"] * width + ["Settlement Report"] * width
               + ["Payments - Settlements"] * len(amounts)])
    ws.append([cell(ws, v, bold=True) for v in
               ["record_ref", "status"] + side + side + amounts])

    empty = [None] * width
    cur.execute("""
        SELECT record_ref, status FROM reconciliation
        ORDER BY CASE status WHEN 'reconciled' THEN 1
                             WHEN 'unreconciled_payment' THEN 2 ELSE 3 END, record_ref""")
    for ref, status in cur.fetchall():
        p, s = pay.get(ref, empty), settle.get(ref, empty)
        diffs = [(a or 0) - (b or 0) for a, b in zip(p[6:], s[6:])]
        ws.append([ref, status, *p, *s, *diffs])


def cell(ws, value, bold=False):
    c = WriteOnlyCell(ws, value)
    if bold:
        c.font = Font(bold=True)
    return c


def write_report(conn, out):
    wb = Workbook(write_only=True)
    with conn.cursor() as cur:
        write_summary(wb.create_sheet("Summary"), cur)
        write_consolidated(wb.create_sheet("Consolidated data"), cur)
    Path(out).parent.mkdir(parents=True, exist_ok=True)
    wb.save(out)
    print(f"report written to {out}")
