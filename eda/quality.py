"""
Data quality rules for the sales lines dataset.

Each rule returns a boolean mask of the rows that FAIL it. Severity:
  error - row is wrong and gets excluded from KPIs
  warn  - row is suspicious, kept, but needs a ticket to the source owner
  info  - expected behaviour worth knowing about (e.g. returns)
"""
from dataclasses import dataclass
from typing import Callable

import pandas as pd

GRAIN = ["order_id", "order_line"]


@dataclass
class Rule:
    name: str
    severity: str
    check: Callable[[pd.DataFrame], pd.Series]
    note: str = ""


def build_rules(as_of: pd.Timestamp) -> list[Rule]:
    return [
        Rule("duplicate_grain", "error",
             lambda d: d.duplicated(subset=GRAIN, keep="first"),
             "same order_id + order_line loaded more than once"),
        Rule("future_order_date", "error",
             lambda d: d["order_date"] > as_of,
             f"order_date after {as_of:%Y-%m-%d}"),
        Rule("discount_out_of_range", "error",
             lambda d: ~d["discount_pct"].between(0, 1),
             "discount_pct should be 0..1"),
        Rule("orphan_product_key", "error",
             lambda d: d["product_key"].notna() & d["category"].isna(),
             "product_key not found in dim_product"),
        Rule("missing_customer_key", "warn",
             lambda d: d["customer_key"].isna(),
             "no customer on the line - shows as Unknown in reports"),
        Rule("zero_unit_price", "warn",
             lambda d: d["unit_price"] == 0,
             "freebies or a pricing bug?"),
        Rule("sold_below_cost", "warn",
             lambda d: (d["quantity"] > 0) & (d["net_sales"] < d["cogs"]),
             "positive line with negative margin"),
        Rule("return_line", "info",
             lambda d: d["quantity"] < 0,
             "negative quantity = return"),
    ]


def run_checks(df: pd.DataFrame, as_of: pd.Timestamp, sample_size: int = 5):
    """Returns (summary table, dict of failing rows per rule, mask of rows to exclude)."""
    results, failures = [], {}
    exclude = pd.Series(False, index=df.index)

    for rule in build_rules(as_of):
        mask = rule.check(df).fillna(False).astype(bool)
        bad = df[mask]
        failures[rule.name] = bad

        if rule.severity == "error":
            exclude |= mask

        results.append({
            "rule": rule.name,
            "severity": rule.severity,
            "failed_rows": int(mask.sum()),
            "failed_pct": round(mask.mean() * 100, 3),
            "net_sales_affected": round(bad["net_sales"].sum(), 2),
            "sample_orders": ", ".join(bad["order_id"].astype(str).head(sample_size)),
            "note": rule.note,
        })

    summary = pd.DataFrame(results)
    on_fail = {"error": "FAIL", "warn": "CHECK", "info": "INFO"}
    summary["status"] = summary["severity"].map(on_fail).where(summary["failed_rows"] > 0, "PASS")
    return summary, failures, exclude
