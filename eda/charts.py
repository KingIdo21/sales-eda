from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import matplotlib.ticker as mtick  # noqa: E402
import pandas as pd  # noqa: E402

BLUE, GREY, ORANGE = "#2F5D8A", "#B8BEC6", "#D9822B"

plt.rcParams.update({
    "figure.dpi": 110,
    "axes.spines.top": False,
    "axes.spines.right": False,
    "axes.titleweight": "bold",
    "axes.titlesize": 11,
    "axes.labelsize": 9,
    "xtick.labelsize": 8,
    "ytick.labelsize": 8,
})

money = mtick.FuncFormatter(lambda x, _: f"{x/1e6:.1f}M" if abs(x) >= 1e6 else f"{x/1e3:.0f}K")


def _save(fig, out_dir: Path, name: str) -> Path:
    path = out_dir / f"{name}.png"
    fig.tight_layout()
    fig.savefig(path, bbox_inches="tight")
    plt.close(fig)
    return path


def monthly_sales(trend: pd.DataFrame, out_dir: Path) -> Path:
    fig, ax = plt.subplots(figsize=(10, 4))
    ax.bar(trend["month"], trend["net_sales"], width=20, color=GREY, label="Net sales")
    ax.plot(trend["month"], trend["sales_3m_avg"], color=BLUE, lw=2, label="3-month avg")
    ax.yaxis.set_major_formatter(money)
    ax.set_title("Net sales by month")
    ax.legend(frameon=False, fontsize=8, loc="upper left")

    ax2 = ax.twinx()
    ax2.plot(trend["month"], trend["aov"], color=ORANGE, lw=1, ls="--", label="AOV")
    ax2.set_ylabel("Avg order value", color=ORANGE)
    ax2.spines["top"].set_visible(False)
    return _save(fig, out_dir, "01_monthly_sales")


def share_bars(table: pd.DataFrame, dim: str, out_dir: Path, name: str) -> Path:
    t = table.sort_values("net_sales")
    fig, ax = plt.subplots(figsize=(7, 0.45 * len(t) + 1))
    bars = ax.barh(t[dim].astype(str), t["net_sales"], color=BLUE)
    ax.bar_label(bars, labels=[f"{s:.1f}%" for s in t["share_pct"]], padding=3, fontsize=8)
    ax.xaxis.set_major_formatter(money)
    ax.set_title(f"Net sales by {dim}")
    return _save(fig, out_dir, name)


def pareto(pareto_df: pd.DataFrame, out_dir: Path) -> Path:
    fig, ax = plt.subplots(figsize=(8, 4))
    x = pareto_df["rank"] / len(pareto_df) * 100
    ax.plot(x, pareto_df["cum_share_pct"], color=BLUE, lw=2)
    ax.axhline(80, color=GREY, ls=":", lw=1)
    a_share = (pareto_df["abc_class"] == "A").mean() * 100
    ax.axvline(a_share, color=ORANGE, ls=":", lw=1)
    ax.annotate(f"{a_share:.0f}% of SKUs = 80% of sales", (a_share, 80),
                xytext=(a_share + 5, 60), fontsize=8,
                arrowprops={"arrowstyle": "->", "color": "#555"})
    ax.set_xlabel("% of SKUs (ranked by sales)")
    ax.set_ylabel("Cumulative % of net sales")
    ax.set_title("Product Pareto / ABC")
    return _save(fig, out_dir, "04_product_pareto")


def order_value_distribution(df: pd.DataFrame, out_dir: Path) -> Path:
    order_values = df.groupby("order_id")["net_sales"].sum()
    order_values = order_values[order_values > 0]
    fig, ax = plt.subplots(figsize=(8, 4))
    ax.hist(order_values, bins=60, color=BLUE, alpha=0.85, log=True)
    med = order_values.median()
    ax.axvline(med, color=ORANGE, lw=1.5)
    ax.text(med, ax.get_ylim()[1] * 0.5, f"  median {med:,.0f}", color=ORANGE, fontsize=8)
    ax.set_xlabel("Order value")
    ax.set_ylabel("Orders (log scale)")
    ax.set_title("Order value distribution")
    return _save(fig, out_dir, "05_order_value_distribution")


def correlation(df: pd.DataFrame, cols: list[str], out_dir: Path) -> Path:
    corr = df[cols].corr()
    fig, ax = plt.subplots(figsize=(5.5, 4.5))
    im = ax.imshow(corr, cmap="RdBu_r", vmin=-1, vmax=1)
    ax.set_xticks(range(len(cols)), cols, rotation=45, ha="right")
    ax.set_yticks(range(len(cols)), cols)
    for i in range(len(cols)):
        for j in range(len(cols)):
            ax.text(j, i, f"{corr.iat[i, j]:.2f}", ha="center", va="center", fontsize=7,
                    color="white" if abs(corr.iat[i, j]) > 0.6 else "black")
    fig.colorbar(im, ax=ax, shrink=0.8)
    ax.set_title("Correlation (line level)")
    return _save(fig, out_dir, "06_correlation")


def null_heatmap(profile: pd.DataFrame, out_dir: Path) -> Path:
    p = profile[profile["nulls"] > 0].sort_values("null_pct")
    fig, ax = plt.subplots(figsize=(7, 0.4 * max(len(p), 1) + 1))
    if p.empty:
        ax.text(0.5, 0.5, "No nulls", ha="center", va="center")
        ax.axis("off")
    else:
        bars = ax.barh(p["column"], p["null_pct"], color=ORANGE)
        ax.bar_label(bars, labels=[f"{v:.2f}%" for v in p["null_pct"]], padding=3, fontsize=8)
        ax.set_xlabel("% null")
    ax.set_title("Columns with missing values")
    return _save(fig, out_dir, "00_nulls")
