import pandas as pd


def column_profile(df: pd.DataFrame) -> pd.DataFrame:
    """One row per column - the stuff you'd normally check by hand in SSMS."""
    rows = []
    n = len(df)
    for col in df.columns:
        s = df[col]
        non_null = s.dropna()
        row = {
            "column": col,
            "dtype": str(s.dtype),
            "rows": n,
            "nulls": int(s.isna().sum()),
            "null_pct": round(s.isna().mean() * 100, 2),
            "distinct": int(s.nunique()),
            "cardinality_pct": round(s.nunique() / n * 100, 2) if n else 0,
            "top_value": None,
            "top_value_pct": None,
            "min": None, "max": None, "mean": None, "median": None, "std": None,
            "zeros": None, "negatives": None,
        }

        if not non_null.empty:
            vc = non_null.value_counts()
            row["top_value"] = str(vc.index[0])
            row["top_value_pct"] = round(vc.iloc[0] / n * 100, 2)

        if pd.api.types.is_numeric_dtype(s) and not pd.api.types.is_bool_dtype(s):
            row.update({
                "min": non_null.min(), "max": non_null.max(),
                "mean": round(non_null.mean(), 2), "median": non_null.median(),
                "std": round(non_null.std(), 2),
                "zeros": int((s == 0).sum()), "negatives": int((s < 0).sum()),
            })
        elif pd.api.types.is_datetime64_any_dtype(s):
            row["min"], row["max"] = non_null.min(), non_null.max()

        rows.append(row)

    return pd.DataFrame(rows)


def numeric_outliers(df: pd.DataFrame, cols, k: float = 1.5) -> pd.DataFrame:
    """IQR fences. Plenty of 'outliers' in sales data are real (big B2B orders),
    so this is for eyeballing, not for dropping rows."""
    out = []
    for col in cols:
        s = df[col].dropna()
        q1, q3 = s.quantile([0.25, 0.75])
        iqr = q3 - q1
        lo, hi = q1 - k * iqr, q3 + k * iqr
        flagged = s[(s < lo) | (s > hi)]
        out.append({
            "column": col, "q1": q1, "q3": q3,
            "lower_fence": round(lo, 2), "upper_fence": round(hi, 2),
            "outliers": len(flagged),
            "outlier_pct": round(len(flagged) / len(s) * 100, 2) if len(s) else 0,
            "outlier_value_share_pct": round(flagged.abs().sum() / s.abs().sum() * 100, 2)
                if s.abs().sum() else 0,
        })
    return pd.DataFrame(out)


def category_breakdown(df: pd.DataFrame, col: str, measure: str = "net_sales") -> pd.DataFrame:
    keys = df[col].astype("string").fillna("(missing)")
    g = (df.groupby(keys)
           .agg(lines=(measure, "size"), total=(measure, "sum"))
           .sort_values("total", ascending=False))
    g["share_pct"] = (g["total"] / g["total"].sum() * 100).round(2)
    return g.reset_index()
