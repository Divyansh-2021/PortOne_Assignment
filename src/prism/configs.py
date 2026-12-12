import csv


def read_config_csv(path):
    """Config rows as dicts: values trimmed, '' -> None, plus config_line (1 = header)."""
    with open(path, encoding="utf-8-sig", newline="") as f:
        header, *rows = list(csv.reader(f))
    return [{**dict(zip(header, (v.strip() or None for v in row))), "config_line": i}
            for i, row in enumerate(rows, start=2) if any(row)]


def load_configs(conn, payment_csv, settlement_csv):
    # CASCADE also empties amazon_transactions (FKs to the configs) -> re-run ingest.
    with conn.transaction(), conn.cursor() as cur:
        cur.execute("TRUNCATE payment_mapping_config, settlement_mapping_config "
                    "RESTART IDENTITY CASCADE")
        for table, path in [("payment_mapping_config", payment_csv),
                            ("settlement_mapping_config", settlement_csv)]:
            rows = read_config_csv(path)
            cols = list(rows[0])
            cur.executemany(f"INSERT INTO {table} ({', '.join(cols)}) "
                            f"VALUES ({', '.join(['%s'] * len(cols))})",
                            [tuple(r[c] for c in cols) for r in rows])
            print(f"{table}: {len(rows)} rules")
