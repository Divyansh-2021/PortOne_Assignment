# PortOne Prism — Amazon payments vs settlement reconciliation

## Run

```sh
py -3.12 -m venv .venv
.venv/Scripts/python -m pip install -e . pytest
# set DATABASE_URL in the environment or in .env

psql "$DATABASE_URL" -f sql/schema.sql

# before fixes (original configs)
python -m prism.cli load-configs --payment-config data/amazon_payment_configs_au_old.csv \
                                 --settlement-config data/amazon_settlement_configs_au.csv
python -m prism.cli ingest --payments data/amazon_payments_data.csv \
                           --settlements data/amazon_settlements_data.txt
python -m prism.cli reconcile
python -m prism.cli report --out reports/report_before.xlsx

# after fixes
psql "$DATABASE_URL" -f MAPPING_FIXES.sql
python -m prism.cli ingest --payments data/amazon_payments_data.csv \
                           --settlements data/amazon_settlements_data.txt
python -m prism.cli reconcile
python -m prism.cli report --out reports/Report_afterFix12345.xlsx

python -m pytest
```

`load-configs` resets the rules to the original CSVs (undoing the fixes) and empties
`amazon_transactions`, so always run `ingest` and `reconcile` after it.

## Schema

  - **`payment_mapping_config`, `settlement_mapping_config`**: one row per config rule.
  Rules are read from the DB, not the CSVs, so a mapping fix is a SQL change only.
  - **`amazon_transactions`**: both files in one table (required as per the Assignment).
  - Source, file and line number columns so every row can be traced back to the input.
  - Mapping result stored on the row (rule id, `record_ref`, `summary_field`), so every
    amount can be traced to the config rule that routed it.
  - One row per amount: payments lines are split by amount column, so both files have the same shape.
  - **`reconciliation`**: one row per `record_ref` with its status.

## Assumptions

The configs are first applied exactly as given. I found the defects from the warnings
`ingest` prints and from the differences in the report, and fixed them in
`MAPPING_FIXES.sql` rather than in code.

In the payments file I skip amounts that are zero, but always keep the `total` column so
that every line is still recorded. All dates are converted to UTC. In the settlement
file, the second line is a summary of the whole settlement; I use it only to check that
the detail rows add up to it.

When more than one rule matches a row, the most specific one is used. If two rules are
equally specific, the one that comes first in the config file wins.

As the brief defines it, a `record_ref` is reconciled when it appears in both files. The
amounts are compared separately in the report's difference columns, and after the fixes
every reconciled `record_ref` should have a difference of zero. 

I also built the `record_ref` by hand for a few entries from both the payments and settlement data, and whenever an entry was present in both, the amounts matched. That is consistent with
treating presence in both files as "reconciled", as the assignment does.

Decisions and results per step are in `PROGRESS.md`.
