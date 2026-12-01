"""
Builds data/sales_dw.sqlite - a small star schema to run the EDA against.

The data is deliberately a bit dirty (same stuff we see coming out of the ERP
extracts): missing customer keys, a product key that isn't in the dimension,
duplicated order lines from a double load, a few future-dated orders,
zero-price lines and returns booked as negative quantity.

    python scripts/build_sample_warehouse.py
"""
import sqlite3
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
DB_PATH = ROOT / "data" / "sales_dw.sqlite"

rng = np.random.default_rng(42)

REGIONS = ["North", "South", "Central", "East", "West"]
SEGMENTS = ["Retail", "SMB", "Enterprise"]
CHANNELS = ["Web", "Store", "Phone", "Marketplace"]

CATALOG = {
    "Laptops": (550, 1800, 0.70),
    "Monitors": (140, 900, 0.72),
    "Accessories": (8, 120, 0.45),
    "Networking": (35, 450, 0.62),
    "Storage": (40, 380, 0.66),
    "Software": (20, 600, 0.20),
}


def dim_customer(n=1800):
    signup = pd.to_datetime("2022-01-01") + pd.to_timedelta(rng.integers(0, 900, n), unit="D")
    return pd.DataFrame({
        "customer_key": np.arange(1, n + 1),
        "customer_id": [f"C{100000 + i}" for i in range(n)],
        "segment": rng.choice(SEGMENTS, n, p=[0.62, 0.28, 0.10]),
        "region": rng.choice(REGIONS, n, p=[0.24, 0.18, 0.26, 0.17, 0.15]),
        "signup_date": signup.strftime("%Y-%m-%d"),
    })


def dim_product():
    rows, key = [], 1
    for category, (lo, hi, cost_ratio) in CATALOG.items():
        for i in range(rng.integers(12, 25)):
            price = round(float(rng.uniform(lo, hi)), 2)
            rows.append({
                "product_key": key,
                "sku": f"{category[:3].upper()}-{1000 + i}",
                "product_name": f"{category} model {i + 1}",
                "category": category,
                "list_price": price,
                "unit_cost": round(price * cost_ratio * rng.uniform(0.9, 1.1), 2),
            })
            key += 1
    return pd.DataFrame(rows)


def fact_sales(customers, products, n_orders=14000):
    start, end = pd.Timestamp("2023-01-01"), pd.Timestamp("2024-12-31")
    days = pd.date_range(start, end, freq="D")

    # Q4 bump + a slow upward trend, otherwise orders would be flat
    weight = 1 + 0.35 * days.month.isin([11, 12]) + np.linspace(0, 0.4, len(days))
    order_dates = rng.choice(days, n_orders, p=weight / weight.sum())

    # a few big accounts buy a lot more often than everyone else
    cust_w = rng.pareto(1.6, len(customers)) + 1
    order_cust = rng.choice(customers["customer_key"], n_orders, p=cust_w / cust_w.sum())

    prod_w = rng.pareto(1.2, len(products)) + 1
    prod_w = prod_w / prod_w.sum()
    price_lookup = products.set_index("product_key")["list_price"]

    lines = []
    for i in range(n_orders):
        order_id = f"SO{2300000 + i}"
        channel = rng.choice(CHANNELS, p=[0.46, 0.30, 0.09, 0.15])
        for line_no in range(1, rng.integers(1, 5) + 1):
            pk = int(rng.choice(products["product_key"], p=prod_w))
            lines.append((
                order_id, line_no, pd.Timestamp(order_dates[i]).strftime("%Y-%m-%d"),
                int(order_cust[i]), pk, channel,
                int(rng.choice([1, 1, 1, 2, 2, 3, 5, 10])),
                float(price_lookup[pk]),
                float(rng.choice([0, 0, 0, 0.05, 0.10, 0.15, 0.20])),
            ))

    df = pd.DataFrame(lines, columns=[
        "order_id", "order_line", "order_date", "customer_key", "product_key",
        "channel", "quantity", "unit_price", "discount_pct",
    ])
    return dirty_up(df)


def dirty_up(df):
    n = len(df)
    df = df.astype({"customer_key": "float"})  # so it can hold NULLs

    df.loc[rng.choice(n, int(n * 0.012), replace=False), "customer_key"] = np.nan
    df.loc[rng.choice(n, 40, replace=False), "product_key"] = 9999          # not in dim_product
    df.loc[rng.choice(n, 25, replace=False), "unit_price"] = 0.0
    df.loc[rng.choice(n, 6, replace=False), "order_date"] = "2025-03-15"     # typo'd year at source
    df.loc[rng.choice(n, 8, replace=False), "discount_pct"] = 1.5            # someone typed 150%

    returns = rng.choice(n, int(n * 0.02), replace=False)
    df.loc[returns, "quantity"] = -df.loc[returns, "quantity"]

    # second load of one day's batch that never got cleaned up
    dupes = df[df["order_date"] == "2024-06-03"]
    return pd.concat([df, dupes], ignore_index=True)


def main():
    DB_PATH.parent.mkdir(exist_ok=True)
    if DB_PATH.exists():
        DB_PATH.unlink()

    customers = dim_customer()
    products = dim_product()
    sales = fact_sales(customers, products)

    with sqlite3.connect(DB_PATH) as con:
        customers.to_sql("dim_customer", con, index=False)
        products.to_sql("dim_product", con, index=False)
        sales.to_sql("fact_sales", con, index=False)

    print(f"{DB_PATH.relative_to(ROOT)}: {len(customers)} customers, "
          f"{len(products)} products, {len(sales)} sales lines")


if __name__ == "__main__":
    main()
