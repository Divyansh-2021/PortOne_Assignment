

BEGIN;

DROP TABLE IF EXISTS reconciliation;
DROP TABLE IF EXISTS amazon_transactions;
DROP TABLE IF EXISTS settlement_mapping_config;
DROP TABLE IF EXISTS payment_mapping_config;

CREATE TABLE payment_mapping_config (
  rule_id                                SERIAL PRIMARY KEY,
  config_line                            INT  NOT NULL,  -- line number in the config CSV
  transaction_type                       TEXT,           -- NULL = catch-all fallback
  description                            TEXT NOT NULL,  -- 'any' = wildcard
  amount_field                           TEXT NOT NULL,
  record_ref                             TEXT NOT NULL,
  to_summary_field_when_positive_amount  TEXT,           -- NULL = not summarised
  to_summary_field_when_negative_amount  TEXT
);

CREATE TABLE settlement_mapping_config (
  rule_id                                SERIAL PRIMARY KEY,
  config_line                            INT  NOT NULL,
  transaction_type                       TEXT,
  amount_type                            TEXT NOT NULL,
  amount_description                     TEXT NOT NULL,  -- 'any' = wildcard
  record_ref                             TEXT,           -- nullable: config line 124 has none
  to_summary_field_when_positive_amount  TEXT,
  to_summary_field_when_negative_amount  TEXT
);

CREATE TABLE amazon_transactions (
  id                  BIGSERIAL PRIMARY KEY,
  source              TEXT NOT NULL CHECK (source IN ('payment','settlement')),
  source_file         TEXT NOT NULL,
  line_number         INT  NOT NULL,
  row_kind            TEXT NOT NULL DEFAULT 'detail'
                      CHECK (row_kind IN ('detail','settlement_summary')),
  settlement_id       TEXT NOT NULL,
  transaction_type    TEXT,
  description         TEXT,          -- payments only
  amount_type         TEXT,          -- settlement only
  amount_description  TEXT,          -- settlement only
  amount_field        TEXT NOT NULL, -- payments: source column; settlement: 'amount'
  amount              NUMERIC(18,2) NOT NULL,
  order_id            TEXT,
  merchant_order_id   TEXT,
  adjustment_id       TEXT,
  shipment_id         TEXT,
  sku                 TEXT,
  quantity            INT,
  posted_at           TIMESTAMPTZ,   -- UTC. payments: Transaction Release Date; settlement: posted-date-time
  order_date          TIMESTAMPTZ,   -- UTC. payments date/time. Audit only, NEVER used in record_ref
  transaction_status  TEXT,
  marketplace         TEXT,
  fulfillment         TEXT,
  order_city          TEXT,
  order_state         TEXT,
  order_postal        TEXT,
  currency            TEXT,
  settlement_start    TIMESTAMPTZ,   -- settlement_summary row only
  settlement_end      TIMESTAMPTZ,
  deposit_date        TIMESTAMPTZ,
  payment_rule_id     INT REFERENCES payment_mapping_config(rule_id) ON DELETE SET NULL,
  settlement_rule_id  INT REFERENCES settlement_mapping_config(rule_id) ON DELETE SET NULL,
  record_ref          TEXT,
  summary_field       TEXT,
  UNIQUE (source_file, line_number, amount_field),
  CHECK (payment_rule_id IS NULL OR settlement_rule_id IS NULL)
);
CREATE INDEX ON amazon_transactions (record_ref, source);
CREATE INDEX ON amazon_transactions (summary_field, source);

-- Step 3: one row per record_ref, rebuilt by `reconcile`.
CREATE TABLE reconciliation (
  record_ref  TEXT PRIMARY KEY,
  status      TEXT NOT NULL CHECK (status IN
                ('reconciled','unreconciled_payment','unreconciled_settlement'))
);

COMMIT;
