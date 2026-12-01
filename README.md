# Sales EDA

The first pass I run on a new sales fact table before it goes anywhere near a
Power BI model. The goal is to answer three questions:

1. **Can I trust it?** Duplicates on the grain, orphan keys, future dates, bad discounts.
2. **What's in it?** Column profile: nulls, cardinality, ranges, outliers.
3. **Does it tell a sensible story?** Monthly trend, MoM/YoY, mix by category/region/channel,
   ABC on products, customer concentration, new vs returning.

The output is an Excel workbook (one sheet per view, so it can be pasted straight into a
data-validation ticket), a folder of PNGs, and a short `summary.md`.

![monthly sales](docs/01_monthly_sales.png)
![pareto](docs/04_product_pareto.png)

## Layout

```
sql/sales_lines.sql              source query: fact + dims, LEFT JOINs so orphans survive
scripts/build_sample_warehouse.py   builds a dirty sample star schema in SQLite
eda/
  source.py      load from SQLite (via the .sql file) or a CSV extract
  profiling.py   column profile, IQR outliers
  quality.py     DQ rules with error / warn / info severity
  kpis.py        headline numbers, monthly trend, breakdowns, Pareto, cohorts
  charts.py      matplotlib charts
  export.py      formatted xlsx and markdown summary
run_eda.py       runs the whole thing
```

## Running it

```bash
pip install -r requirements.txt
python scripts/build_sample_warehouse.py
python run_eda.py --as-of 2024-12-31
```

Options:

| flag | default | |
|---|---|---|
| `--db` | `data/sales_dw.sqlite` | SQLite file |
| `--sql` | `sql/sales_lines.sql` | query that returns the line-level dataset |
| `--csv` | | use a CSV extract instead of the DB |
| `--as-of` | today | cut-off for the future-date rule |
| `--out` | `output/` | where results go |

To use it against a real source, change the query in `sql/` (or export to CSV) so it returns
the same column names, which are listed in `sql/sales_lines.sql`. For SQL Server, swap
`sqlite3.connect` in `eda/source.py` for a SQLAlchemy/pyodbc connection.

## How the DQ rules feed the KPIs

| severity | meaning | effect |
|---|---|---|
| error | row is wrong (dupe, orphan, future date, discount > 100%) | dropped before KPIs |
| warn | suspicious (missing customer, zero price, sold below cost) | kept, flagged |
| info | expected but worth knowing (returns) | kept |

Every rule reports row count, % of rows, net sales affected and sample order ids. The
`dq_samples` sheet holds up to 20 failing rows per rule.

Add a rule by appending a `Rule(...)` to `build_rules()` in `eda/quality.py`. The check is a
function that takes the dataframe and returns a boolean mask of the rows that fail.

## Measures

- `net_sales = quantity * unit_price * (1 - discount_pct)`
- `cogs = quantity * unit_cost`
- gross margin % = (net_sales - cogs) / net_sales
- AOV = net_sales / distinct orders
- return rate = |net sales on negative lines| / net sales on positive lines
- ABC: A = SKUs making up the first 80% of sales, B = next 15%, C = the rest

If the DAX measures in the semantic model use the same definitions, you can reconcile the
report against this output line by line.
