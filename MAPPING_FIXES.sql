BEGIN;

-- Fix 1: payments line 65 promotional_rebates: expenses_other -> expenses_promotional_rebates (as settlement 72/73)
UPDATE payment_mapping_config
SET to_summary_field_when_positive_amount = 'expenses_promotional_rebates',
    to_summary_field_when_negative_amount = 'expenses_promotional_rebates'
WHERE config_line = 65;

-- Fix 2: tax parts on settlement lines 63, 95, 118: sales_shipping -> sales_product_charges, and drop
-- payments duplicate line 5 (-> sales_shipping). Payments keeps all tax in sales_product_charges.
UPDATE settlement_mapping_config
SET to_summary_field_when_positive_amount = 'sales_product_charges',
    to_summary_field_when_negative_amount = 'sales_product_charges'
WHERE config_line IN (63, 95, 118);

DELETE FROM payment_mapping_config WHERE config_line = 5; --It was a duplicate

-- Fix 3: gift wrap. Payments line 70 gift_wrap_credits: sales_gift_wrap_credits (no Summary line) -> sales_other
-- (as settlement 66 GiftWrap). Settlement line 61 GiftWrapTax: sales_other -> sales_product_charges (tax, as fix 2).
UPDATE payment_mapping_config
SET to_summary_field_when_positive_amount = 'sales_other',
    to_summary_field_when_negative_amount = 'sales_other'
WHERE config_line = 70;

UPDATE settlement_mapping_config
SET to_summary_field_when_positive_amount = 'sales_product_charges',
    to_summary_field_when_negative_amount = 'sales_product_charges'
WHERE config_line = 61;

-- Fix 4: payments line 14 REFUND sales_tax_collected: no summary field -> refunded_expenses
-- (as settlement refund tax lines 4, 11, 12, 20).
UPDATE payment_mapping_config
SET to_summary_field_when_positive_amount = 'refunded_expenses',
    to_summary_field_when_negative_amount = 'refunded_expenses'
WHERE config_line = 14;

-- Fix 5: payments line 63 TRANSFER description TO_ACCOUNT_ENDING never matches the data
-- ("To account ending with: 334"), so transfers fell to catch-all line 110 -> expenses_amazon_fees.
-- Description -> 'any' (account number varies). Transfer total stays unsummarised, as the rule intends.
UPDATE payment_mapping_config SET description = 'any' WHERE config_line = 63;

COMMIT;
