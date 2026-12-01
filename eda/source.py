import sqlite3
from pathlib import Path

import pandas as pd

DATE_COLS = ["order_date", "signup_date"]


def read_sql_file(db_path: Path, sql_path: Path) -> pd.DataFrame:
    query = Path(sql_path).read_text()
    with sqlite3.connect(db_path) as con:
        df = pd.read_sql_query(query, con)
    return _fix_types(df)


def read_csv(path: Path) -> pd.DataFrame:
    return _fix_types(pd.read_csv(path))


def _fix_types(df: pd.DataFrame) -> pd.DataFrame:
    for col in DATE_COLS:
        if col in df.columns:
            df[col] = pd.to_datetime(df[col], errors="coerce")
    # sqlite hands back FLOAT for nullable int keys
    for col in ("customer_key", "product_key"):
        if col in df.columns:
            df[col] = df[col].astype("Int64")
    return df
