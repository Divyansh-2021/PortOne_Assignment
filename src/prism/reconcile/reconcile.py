RECONCILE_SQL = """
    INSERT INTO reconciliation (record_ref, status)
    SELECT record_ref,
           CASE WHEN bool_and(source = 'payment')    THEN 'unreconciled_payment'
                WHEN bool_and(source = 'settlement') THEN 'unreconciled_settlement'
                ELSE 'reconciled' END
    FROM amazon_transactions
    WHERE record_ref IS NOT NULL
    GROUP BY record_ref
"""

## I built reconcilation separate to injestion and mapping. I could have done it with injestion but it added unneccessary complexity

def reconcile(conn):
    with conn.transaction(), conn.cursor() as cur:
        cur.execute("TRUNCATE reconciliation")
        cur.execute(RECONCILE_SQL)
        cur.execute("SELECT status, COUNT(*) FROM reconciliation GROUP BY status ORDER BY status")
        for status, refs in cur.fetchall():
            print(f"{status:<25}{refs:>7}")
