from collections import defaultdict
from decimal import Decimal


class Summary:
    """Per-bucket totals, built while rows are ingested."""

    def __init__(self):
        self.totals = defaultdict(Decimal)

    def add(self, row):
        if row["summary_field"]:
            self.totals[(row["source"], row["summary_field"])] += row["amount"]

    def check(self, cur):
        print("[5] summary totals:")
        for (source, field), total in sorted(self.totals.items()):
            print(f"    {source:<11} {field:<40} {total:>14,.2f}")
        cur.execute("""
            SELECT source, summary_field, SUM(amount) FROM amazon_transactions
            WHERE summary_field IS NOT NULL GROUP BY 1, 2""")
        if dict(self.totals) != {(s, f): t for s, f, t in cur.fetchall()}:
            raise RuntimeError("running totals != SQL totals (code bug)")
        print("    running totals == SQL totals: OK")
