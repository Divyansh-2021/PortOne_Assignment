import argparse
import itertools
import sys

from prism import db
from prism.configs import load_configs
from prism.ingestion.loader import copy_rows, run_checks
from prism.ingestion.payments import parse_payments
from prism.ingestion.settlements import parse_settlements
from prism.mapping.mapper import Mapper
from prism.mapping.rules import read_rules
from prism.mapping.summary import Summary
from prism.reconcile.reconcile import reconcile
from prism.report.report import write_report


def ingest(conn, payments_path, settlements_path):
    payment_rules, settlement_rules = read_rules(conn)
    if not payment_rules or not settlement_rules:
        sys.exit("config tables are empty: run load-configs first")
    mapper, summary = Mapper(payment_rules, settlement_rules), Summary()

    def rows():
        for row in itertools.chain(parse_payments(payments_path),
                                   parse_settlements(settlements_path)):
            mapper.map_row(row)
            summary.add(row)  # summary is built during ingestion
            yield row

    # truncate + reload + checks in one transaction
    with conn.transaction(), conn.cursor() as cur:
        cur.execute("TRUNCATE amazon_transactions RESTART IDENTITY")
        print(f"inserted {copy_rows(cur, rows())} rows")
        run_checks(cur)
        mapper.print_issues()
        summary.check(cur)


def main():
    parser = argparse.ArgumentParser(prog="prism")
    sub = parser.add_subparsers(dest="command", required=True)
    lc = sub.add_parser("load-configs")
    lc.add_argument("--payment-config", required=True)
    lc.add_argument("--settlement-config", required=True)
    ing = sub.add_parser("ingest")
    ing.add_argument("--payments", required=True)
    ing.add_argument("--settlements", required=True)
    sub.add_parser("reconcile")
    rep = sub.add_parser("report")
    rep.add_argument("--out", default="reports/report.xlsx")
    args = parser.parse_args()

    with db.connect() as conn:
        if args.command == "load-configs":
            load_configs(conn, args.payment_config, args.settlement_config)
        elif args.command == "ingest":
            ingest(conn, args.payments, args.settlements)
        elif args.command == "reconcile":
            reconcile(conn)
        else:
            write_report(conn, args.out)


if __name__ == "__main__":
    main()
