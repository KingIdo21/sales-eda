"""
Sales EDA run: profile -> DQ checks -> KPIs -> charts -> Excel + markdown.

    python run_eda.py
    python run_eda.py --as-of 2024-12-31 --out output/2024_close
    python run_eda.py --csv exports/sales_lines.csv
"""
import argparse
import logging
from datetime import date
from pathlib import Path

import pandas as pd

from eda import charts, export, kpis, profiling, quality, source

ROOT = Path(__file__).resolve().parent
NUMERIC_COLS = ["quantity", "unit_price", "discount_pct", "unit_cost", "net_sales", "cogs"]

log = logging.getLogger("eda")


def parse_args():
    p = argparse.ArgumentParser(description="Exploratory analysis of the sales lines dataset")
    p.add_argument("--db", type=Path, default=ROOT / "data" / "sales_dw.sqlite")
    p.add_argument("--sql", type=Path, default=ROOT / "sql" / "sales_lines.sql")
    p.add_argument("--csv", type=Path, help="read a CSV extract instead of the database")
    p.add_argument("--as-of", type=pd.Timestamp, default=pd.Timestamp(date.today()),
                   help="cut-off date; anything after this is treated as a future date")
    p.add_argument("--out", type=Path, default=ROOT / "output")
    return p.parse_args()


def observations(dq, trend, by_category, concentration, pareto_df) -> list[str]:
    """Plain-language callouts for the summary. Kept short on purpose."""
    notes = []

    for r in dq[dq["status"] == "FAIL"].itertuples():
        notes.append(f"DQ: {r.failed_rows:,} rows fail `{r.rule}` ({r.note}); "
                     f"{r.net_sales_affected:,.0f} of sales excluded.")

    full = trend.dropna(subset=["mom_pct"])
    if not full.empty:
        worst = full.loc[full["mom_pct"].idxmin()]
        best = full.loc[full["mom_pct"].idxmax()]
        notes.append(f"Biggest MoM drop: {worst['month']:%b %Y} ({worst['mom_pct']:+.1f}%), "
                     f"biggest jump: {best['month']:%b %Y} ({best['mom_pct']:+.1f}%).")

    yoy = trend.dropna(subset=["yoy_pct"])
    if not yoy.empty:
        notes.append(f"Average YoY growth over the last {len(yoy)} months: "
                     f"{yoy['yoy_pct'].mean():+.1f}%.")

    top = by_category.iloc[0]
    low_margin = by_category.sort_values("gross_margin_pct").iloc[0]
    notes.append(f"{top['category']} is the largest category at {top['share_pct']:.1f}% of sales; "
                 f"{low_margin['category']} has the thinnest margin "
                 f"({low_margin['gross_margin_pct']:.1f}%).")

    top10 = concentration.loc[concentration["top_customers_pct"] == 10, "share_of_sales_pct"].iat[0]
    notes.append(f"Top 10% of customers bring in {top10:.1f}% of sales.")

    a_skus = (pareto_df["abc_class"] == "A").sum()
    notes.append(f"{a_skus} of {len(pareto_df)} SKUs are class A (first 80% of sales).")
    return notes


def main():
    args = parse_args()
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)-5s %(message)s",
                        datefmt="%H:%M:%S")
    args.out.mkdir(parents=True, exist_ok=True)
    chart_dir = args.out / "charts"
    chart_dir.mkdir(exist_ok=True)

    if args.csv:
        log.info("reading %s", args.csv)
        raw = source.read_csv(args.csv)
    else:
        if not args.db.exists():
            raise SystemExit(f"{args.db} not found - run scripts/build_sample_warehouse.py first")
        log.info("reading %s using %s", args.db.name, args.sql.name)
        raw = source.read_sql_file(args.db, args.sql)
    log.info("%s rows, %s columns", f"{len(raw):,}", raw.shape[1])

    # 1. profile the raw extract, before anything is filtered
    profile = profiling.column_profile(raw)
    outliers = profiling.numeric_outliers(raw, NUMERIC_COLS)

    # 2. data quality
    dq, failures, exclude = quality.run_checks(raw, args.as_of)
    for r in dq[dq["status"] != "PASS"].itertuples():
        log.warning("%-22s %-5s %6s rows", r.rule, r.severity, f"{r.failed_rows:,}")
    clean = raw[~exclude].copy()
    log.info("%s rows excluded, %s left for KPIs", f"{exclude.sum():,}", f"{len(clean):,}")

    # 3. KPIs on the clean set
    head = kpis.headline(clean)
    trend = kpis.monthly_trend(clean)
    by_category = kpis.sales_by(clean, ["category"])
    by_region = kpis.sales_by(clean, ["region"])
    by_channel = kpis.sales_by(clean, ["channel"])
    by_region_segment = kpis.sales_by(clean, ["region", "segment"])
    pareto_df = kpis.product_pareto(clean)
    new_vs_ret = kpis.customer_new_vs_returning(clean)
    concentration = kpis.customer_concentration(clean)
    weekday = kpis.weekday_profile(clean)

    # 4. charts
    pngs = [
        charts.null_heatmap(profile, chart_dir),
        charts.monthly_sales(trend, chart_dir),
        charts.share_bars(by_category, "category", chart_dir, "02_sales_by_category"),
        charts.share_bars(by_region, "region", chart_dir, "03_sales_by_region"),
        charts.pareto(pareto_df, chart_dir),
        charts.order_value_distribution(clean, chart_dir),
        charts.correlation(clean, NUMERIC_COLS, chart_dir),
    ]
    log.info("%d charts written to %s", len(pngs), chart_dir)

    # 5. outputs
    headline_df = pd.DataFrame(list(head.items()), columns=["metric", "value"])
    headline_df["value"] = headline_df["value"].astype(str)
    dq_samples = pd.concat(
        [f.head(20).assign(failed_rule=name) for name, f in failures.items() if len(f)],
        ignore_index=True,
    )

    workbook = args.out / "sales_eda.xlsx"
    export.write_workbook(workbook, {
        "headline": headline_df,
        "data_quality": dq,
        "dq_samples": dq_samples,
        "column_profile": profile,
        "outliers_iqr": outliers,
        "monthly_trend": trend,
        "by_category": by_category,
        "by_region": by_region,
        "by_channel": by_channel,
        "by_region_segment": by_region_segment,
        "product_pareto": pareto_df,
        "new_vs_returning": new_vs_ret,
        "customer_concentration": concentration,
        "weekday": weekday,
    }, sorted(pngs))

    notes = observations(dq, trend, by_category, concentration, pareto_df)
    export.write_markdown_summary(args.out / "summary.md", head, dq,
                                  int(exclude.sum()), len(raw), notes)

    log.info("done -> %s, %s", workbook, args.out / "summary.md")
    for n in notes:
        print(" -", n)


if __name__ == "__main__":
    main()
