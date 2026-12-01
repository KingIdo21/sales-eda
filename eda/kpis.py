import numpy as np
import pandas as pd


def headline(df: pd.DataFrame) -> dict:
    sales = df["net_sales"].sum()
    margin = sales - df["cogs"].sum()
    orders = df["order_id"].nunique()
    return {
        "net_sales": round(sales, 2),
        "gross_margin": round(margin, 2),
        "gross_margin_pct": round(margin / sales * 100, 2) if sales else np.nan,
        "orders": orders,
        "customers": df["customer_key"].nunique(),
        "avg_order_value": round(sales / orders, 2) if orders else np.nan,
        "units": int(df["quantity"].sum()),
        "return_rate_pct": round(
            -df.loc[df["quantity"] < 0, "net_sales"].sum()
            / df.loc[df["quantity"] > 0, "net_sales"].sum() * 100, 2),
        "first_date": df["order_date"].min().date(),
        "last_date": df["order_date"].max().date(),
    }


def monthly_trend(df: pd.DataFrame) -> pd.DataFrame:
    m = (df.assign(month=df["order_date"].dt.to_period("M"))
           .groupby("month")
           .agg(net_sales=("net_sales", "sum"),
                cogs=("cogs", "sum"),
                orders=("order_id", "nunique"),
                customers=("customer_key", "nunique"),
                units=("quantity", "sum")))

    m["gross_margin_pct"] = ((m["net_sales"] - m["cogs"]) / m["net_sales"] * 100).round(2)
    m["aov"] = (m["net_sales"] / m["orders"]).round(2)
    m["mom_pct"] = (m["net_sales"].pct_change() * 100).round(2)
    m["yoy_pct"] = (m["net_sales"].pct_change(12) * 100).round(2)
    m["sales_3m_avg"] = m["net_sales"].rolling(3).mean().round(2)
    m["ytd_sales"] = m.groupby(m.index.year)["net_sales"].cumsum()

    m.index = m.index.to_timestamp()
    return m.drop(columns="cogs").reset_index()


def sales_by(df: pd.DataFrame, dims: list[str]) -> pd.DataFrame:
    labelled = df.assign(**{d: df[d].astype("string").fillna("Unknown") for d in dims})
    g = (labelled.groupby(dims)
           .agg(net_sales=("net_sales", "sum"), cogs=("cogs", "sum"),
                orders=("order_id", "nunique"), units=("quantity", "sum")))
    g["gross_margin_pct"] = ((g["net_sales"] - g["cogs"]) / g["net_sales"] * 100).round(2)
    g["share_pct"] = (g["net_sales"] / g["net_sales"].sum() * 100).round(2)
    return g.drop(columns="cogs").sort_values("net_sales", ascending=False).reset_index()


def product_pareto(df: pd.DataFrame) -> pd.DataFrame:
    p = (df.groupby(["sku", "category"])["net_sales"].sum()
           .sort_values(ascending=False).reset_index())
    p["rank"] = np.arange(1, len(p) + 1)
    p["cum_share_pct"] = (p["net_sales"].cumsum() / p["net_sales"].sum() * 100).round(2)
    p["abc_class"] = pd.cut(p["cum_share_pct"], [0, 80, 95, 100.01], labels=["A", "B", "C"])
    return p


def customer_new_vs_returning(df: pd.DataFrame) -> pd.DataFrame:
    known = df.dropna(subset=["customer_key"]).copy()
    known["month"] = known["order_date"].dt.to_period("M")
    first = known.groupby("customer_key")["month"].transform("min")
    known["customer_type"] = np.where(known["month"] == first, "new", "returning")

    out = (known.groupby(["month", "customer_type"])
                .agg(customers=("customer_key", "nunique"), net_sales=("net_sales", "sum"))
                .unstack("customer_type", fill_value=0))
    out.columns = [f"{metric}_{ctype}" for metric, ctype in out.columns]
    out.index = out.index.to_timestamp()
    return out.reset_index()


def customer_concentration(df: pd.DataFrame) -> pd.DataFrame:
    """How dependent is revenue on the top accounts."""
    c = df.dropna(subset=["customer_key"]).groupby("customer_key")["net_sales"].sum()
    c = c.sort_values(ascending=False)
    total = c.sum()
    rows = []
    for pct in (1, 5, 10, 20, 50):
        n = max(1, int(len(c) * pct / 100))
        rows.append({"top_customers_pct": pct, "customers": n,
                     "share_of_sales_pct": round(c.head(n).sum() / total * 100, 2)})
    return pd.DataFrame(rows)


def weekday_profile(df: pd.DataFrame) -> pd.DataFrame:
    order = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]
    w = (df.assign(weekday=df["order_date"].dt.day_name())
           .groupby("weekday")
           .agg(net_sales=("net_sales", "sum"), orders=("order_id", "nunique"))
           .reindex(order))
    w["avg_order_value"] = (w["net_sales"] / w["orders"]).round(2)
    return w.reset_index()
