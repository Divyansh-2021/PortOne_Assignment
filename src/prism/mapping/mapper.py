import logging
from collections import Counter, defaultdict

from prism.mapping.normalise import norm
from prism.mapping.record_ref import build_record_ref
from prism.mapping.rules import RuleSet

log = logging.getLogger(__name__)


class Mapper:
    def __init__(self, payment_rules, settlement_rules):
        self.rules = {"payment": RuleSet(payment_rules), "settlement": RuleSet(settlement_rules)}
        self.issues = defaultdict(Counter)  # kind -> {key: row count}

    def warn(self, kind, key):
        if key not in self.issues[kind]:  # log each distinct problem once
            log.warning("%s %s", kind, key)
        self.issues[kind][key] += 1

    def map_row(self, row):
        """Fill payment_rule_id / settlement_rule_id, record_ref, summary_field in place."""
        row.update(payment_rule_id=None, settlement_rule_id=None,
                   record_ref=None, summary_field=None)
        if row["row_kind"] != "detail":
            return row
        source = row["source"]
        if source == "payment":
            key = (row["transaction_type"], row["amount_field"], row["description"])
        else:
            key = (row["transaction_type"], row["amount_type"], row["amount_description"])

        matches = self.rules[source].find(*key)
        if not matches:
            self.warn("UNMATCHED", (source, *map(norm, key)))
            return row
        if len(matches) > 1:
            self.warn("AMBIGUOUS_RULE", (source, tuple(r.rule_id for r in matches)))
        rule = matches[0]

        row[f"{source}_rule_id"] = rule.rule_id
        row["record_ref"] = build_record_ref(
            rule.record_ref, row,
            lambda kind, token: self.warn(kind, (source, rule.config_line, token)))
        if row["amount"] > 0:
            row["summary_field"] = rule.positive
        elif row["amount"] < 0:
            row["summary_field"] = rule.negative
        return row

    def print_issues(self):
        print("[4] mapping issues:")
        for kind in ("UNMATCHED", "AMBIGUOUS_RULE", "UNKNOWN_TOKEN", "EMPTY_TOKEN"):
            counts = self.issues[kind]
            print(f"    {kind}: {sum(counts.values())} rows")
            for key, n in counts.most_common():
                print(f"        {n:>6}  {key}")
