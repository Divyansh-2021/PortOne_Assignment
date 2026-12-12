from collections import defaultdict, namedtuple

from prism.mapping.normalise import norm

# key = amount_field (payments) / amount_type (settlement)
# desc = description (payments) / amount_description (settlement), 'any' = wildcard
Rule = namedtuple("Rule", "rule_id config_line transaction_type key desc record_ref "
                          "positive negative")

SUMMARY = "to_summary_field_when_positive_amount, to_summary_field_when_negative_amount"


def read_rules(conn):
    payment = conn.execute(f"""
        SELECT rule_id, config_line, transaction_type, amount_field, description,
               record_ref, {SUMMARY} FROM payment_mapping_config""").fetchall()
    settlement = conn.execute(f"""
        SELECT rule_id, config_line, transaction_type, amount_type, amount_description,
               record_ref, {SUMMARY} FROM settlement_mapping_config""").fetchall()
    return [Rule(*r) for r in payment], [Rule(*r) for r in settlement]


class RuleSet:
    def __init__(self, rules):
        self.index = defaultdict(list)
        for rule in sorted(rules, key=lambda r: r.config_line):
            self.index[(norm(rule.transaction_type), norm(rule.key), norm(rule.desc))].append(rule)

    def find(self, transaction_type, key, desc):
        """All rules at the first precedence level that matches (lowest config_line first):
        1. type + desc   2. type + any   3. catch-all + desc   4. catch-all + any"""
        t, k, d = norm(transaction_type), norm(key), norm(desc)
        for level in [(t, k, d), (t, k, "ANY"), (None, k, d), (None, k, "ANY")]:
            if level in self.index:
                return self.index[level]
        return []
