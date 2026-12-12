# PROGRESS

## Coding decision

I have used Python instead of Go because of my expertise with the language, the time
crunch (I was caught up with something till Friday noon), and Python's very good
libraries and environment.

However, I can do the same in Go. Language is not an issue.

## Decisions and why

**Both files go into one table, with one row per amount.** The assignment asks for a
single table. A settlement line carries one amount, while a payments line carries about
ten (product sales, fees, tax, and so on). Splitting each payments line into one row
per amount puts both files in the same shape, so mapping and summing work the same way
for both sources.

**Mapping happens during ingestion.** Each row is mapped as soon as it is parsed, and
the summary totals are added up in the same pass. That way the summary is ready the
moment ingestion finishes. To make sure the running totals are right, I compare them
with a SQL `GROUP BY` at the end.

This running summary is only printed in the logs. In the Excel report, the summary is
calculated with SQL. I didn't feel the need to add complexity to build the report's
summary from the running totals, though they serve as a good check in the logs.

**The configs are loaded into the database once, and mapping reads them from there.**
`load-configs` loads the two config CSVs into the config tables. After that, `ingest`
maps every row using the rules in those tables and never opens the CSVs again. That
makes every mapping fix a data change in `MAPPING_FIXES.sql`, with no code change needed.

To rerun the entire pipeline or undo the fixes, we just need to reload the configs
before the ingest step.

**Raw values are stored as they appear in the file.** Matching needs normalised text
(spaces become `_`, everything uppercase), but that only happens in memory. Each row
keeps its file name and line number, so any number in the DB can be checked against
the input file directly. I did this to keep the data consistent between the source
files and our schema.

**The payments `total` row is always kept, even when it is zero.** Some payments lines
have every amount at zero. Without the `total` row they would vanish from the DB
entirely. It also lets me check that every line's components add up to its total.

**Zero-amount settlement lines are kept.** 47 settlement lines have an amount of 0.00.
A settlement line has only one amount, so skipping it would drop the line altogether.

**Dates are converted to UTC so both files use the same standard.** The payments file mixes full and short month names
("July" and "Aug"), so both are accepted, and the `GMT+9` offset is read from each
value rather than assumed.

**When two rules match equally, the first one in the config wins.** The payments config
has duplicate rules. Instead of failing, I pick the lower config line and print an
AMBIGUOUS_RULE warning, so the duplicate is visible and can be fixed. Any inconsistency
that comes from this choice shows up in the report and is fixed in steps 4 and 5.

**Reconciliation only looks at whether a `record_ref` is in both files.** That is how
the brief defines it.

I compared the amounts separately, in the report. I kept reconciliation as its own step after ingestion, because doing it inside ingestion added complexity for no real gain.

**The report follows the sample's Summary layout.** Each Summary line maps to one
summary field (`SECTIONS` in `report.py`). Lines that no config rule routes anything to
stay at 0. 

I added two columns for **unreconciled payments** and **settlements**. They show that
what's left is unreconciled money rather than a mapping error.
I know these additional columns are not part of the output requirement. However, I took
the liberty of adding them because they paint a more **complete picture**.

**Fixes go into the config, not the code.** Every defect was traced to a specific config
row and fixed with SQL in `MAPPING_FIXES.sql`.

## Step 1–3 results (original configs)

- 162,990 rows: 108,010 from payments (23,026 lines) and 54,980 from settlement
  (including the summary row).
- Settlement detail rows add up to the summary amount, 212,118.95. Every payments line
  balances against its total.
- Reconciled 13,289, unreconciled payments 9,441, unreconciled settlements 0.

## Step 5: mapping fixes

In every fix, I changed either the payments or the settlement config, and only rarely
both. Each defect was one of three kinds: the rule was **too narrow** (fix: make it
broader), the mapping was **missing** (I added it), or it was **plain wrong** (I matched
it to the other config).

| Fix | Config row | Was | Now | Why |
|---|---|---|---|---|
| 1 | payments 65 (ORDER promotional_rebates) | expenses_other | expenses_promotional_rebates | Settlement (lines 72/73) puts the same rebates under Promo rebates |
| 2 | settlement 63 (ShippingTax), 95 (TaxDiscount), 118 (LVG tax on shipping) | sales_shipping | sales_product_charges | Payments has one tax column and sends all of it to Product Charges, so it can't be split. Settlement now keeps every tax part there too |
| 2 | payments 5 (ORDER low_value_goods) | sales_shipping | deleted | Duplicate of line 6 (Product Charges); the lower line was being used |
| 3 | payments 70 (ORDER gift_wrap_credits) | sales_gift_wrap_credits | sales_other | That field has no Summary line; settlement puts gift wrap under Other (line 66) |
| 3 | settlement 61 (GiftWrapTax) | sales_other | sales_product_charges | Payments counts gift wrap tax inside its single tax column (same reason as fix 2) |
| 4 | payments 14 (REFUND sales_tax_collected) | nothing | refunded_expenses | Refund tax was dropped; settlement counts it as refunded expenses |
| 5 | payments 63 (TRANSFER) | description TO_ACCOUNT_ENDING | any | The data says "To account ending with: 334", so the rule never matched and the payout fell to the catch-all rule, which counted it as an Amazon fee (-231,676.27) |

After the fixes, every reconciled `record_ref` has a difference of 0 on every Summary
line, down from about 4,800 refs with differences before.

## What is left and why it can't be closed

The settlement file covers a single settlement, **12395580393**. The payments that remain
unreconciled (9,443 refs) fall into three groups:

- **Other settlements.** Payments that belong to 12370691583, 12382593803 and
  12407469483, which aren't in the settlement file.
- **Deferred payments.** Money Amazon hasn't released yet, so it isn't in this
  settlement.
- **Bank transfers.** Two payouts to the seller's bank account (payments file lines
  1396 and 16605). The settlement file doesn't list payouts as lines.

The released payments for settlement 12395580393, excluding the transfer, add up to
exactly 212,118.95, the settlement file's total.

Smaller items:

- 25 payments lines in this settlement have every amount at zero. They don't affect any
  number.

- Each transfer's `other` row has no Transfer rule of its own, so it falls to catch-all
  line 111 and gets a different `record_ref` from its `total` row. No amount is
  affected. A new rule `TRANSFER / any / other` would fix it. 

  I haven't inserted a rule for Transfer, but it can be added. I wasn't sure I should
  handle it without consulting.

- **Some config rows are wrong** but no row in this data uses them, so they don't change any
  number: payments line 72 (a duplicate of 71), and settlement lines 124 (empty
  `record_ref`) and 138 (a junk `record_ref`).
