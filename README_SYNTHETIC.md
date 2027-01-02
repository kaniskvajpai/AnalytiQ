# AnalytIQ | Superstore retail intelligence

**Python · pandas · SQL (SQLite) · Streamlit · Power BI-ready data & DAX**

End-to-end exploratory analysis for a retail operations team: compare sales and profit by category, region, and customer segment; monitor order statuses and shipping lag; and turn the result into a filterable dashboard.

> **Data notice:** The original Superstore dataset was generated with Faker and random values. The bundled 878-order snapshot is synthetic, stripped of direct identifiers, and reconciled against the original supplied EDA results. No production company or customer impact is claimed. The original `.pbix` was not supplied. A new native Power BI Project (PBIP/PBIR) is included with three report pages and a semantic model; static validation has passed, and the project owner opened it in Windows Power BI Desktop and provided screenshots of all three rendered pages, including filtered and unfiltered views. The Streamlit application was executed and tested.

## Power BI Desktop — report screenshots

Actual screenshots supplied by the project owner after opening the native project in Windows Power BI Desktop. The charts display synthetic Superstore data, not production transactions.

**Executive overview — East region selected (210 orders)**

![Executive overview showing East region filter and 210 orders](docs/screenshots/powerbi-executive-east.png)

**Categories & segments — all data (878 orders; 12.32M recorded sales; 3.00M recorded profit; 24.36% weighted margin)**

![Categories and segments report with unfiltered totals](docs/screenshots/powerbi-categories-segments.png)

**Fulfilment & inventory — Electronics selected (230 orders; 64 delivered; 50.43% returned or cancelled)**

![Fulfilment and inventory report showing Electronics filter](docs/screenshots/powerbi-fulfilment-electronics.png)

[Aggregate portfolio overview](docs/overview.svg) · [Native Power BI project](powerbi/AnalytIQ.pbip)

## Findings from the archived snapshot

| Metric | Recomputed value |
|---|---:|
| Distinct orders | 878 |
| Recorded sales | 12,321,779.78 |
| Recorded profit | 3,002,066.21 |
| Weighted recorded profit margin | 24.36% |
| Orders marked Delivered | 224 (25.51%) |
| Orders marked Return or Cancel | 49.20% |

- Electronics led recorded profit; South led recorded profit among regions; Small Business led among customer segments.
- The source records orders regardless of delivery status. Recorded revenue is **not recognized revenue**, and status counts do not establish financial loss.
- The original generator attempted 1,000 records but appended only in the non-reorder branch, retaining 878 orders and excluding stock below 10. Its sales formula also divided fractional discounts by 1,000 rather than using the fraction. The archived results are preserved, not silently corrected.
- A separate seeded generator fixes both problems and has tests proving row count, arithmetic, reproducibility and reorder inclusion. Its output is a new fictional dataset, not revised historical results.

See [aggregate evidence](reports/original_snapshot.json), [data contract](docs/data-dictionary.md), and [browser dashboard preview](docs/dashboard.html) (download and open in a browser).

## Quick start

Python 3.11 or 3.12 recommended; dashboard verified on Python 3.12.

```bash
git clone https://github.com/kaniskvajpai/AnalytiQ.git
cd AnalytiQ
python -m venv .venv
```

Windows PowerShell:

```powershell
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python -m streamlit run app.py
```

macOS/Linux: run `source .venv/bin/activate` before installing and launching.

The app loads the bundled sanitized synthetic snapshot automatically. Date, category, region, segment and delivery-status slicers update the metrics and charts together. It handles an empty filter selection explicitly and can export a filtered aggregate summary. No credentials or downloads are needed.

### Reproduce the EDA and SQL export

```bash
python -m analytiq.pipeline --input sample_data/superstore_synthetic_sanitized.csv --source "Archived synthetic Superstore dataset"
python -m unittest discover -s tests -v
```

The validated pipeline writes a local fact CSV, breakdown CSV files, a JSON report, and a SQLite database under `artifacts/local/`. Open [the EDA notebook](notebooks/superstore_eda.ipynb) in Jupyter or Colab from the project root (for Colab, clone the repository and make it the working directory, and install requirements first). Its outputs are intentionally cleared so no source identifiers can leak.

The SQL queries in [sql/analysis.sql](sql/analysis.sql) work against the generated `analytics.sqlite`. For example:

```python
import sqlite3
with sqlite3.connect("artifacts/local/analytics.sqlite") as conn:
    print(conn.execute("SELECT COUNT(*), ROUND(SUM(recorded_sales), 2) FROM fact_orders").fetchone())
```

### Generate an independent, corrected synthetic dataset

```bash
python -m analytiq.generate_demo --output data/generated_superstore.csv --rows 1000 --seed 42
python -m analytiq.pipeline --input data/generated_superstore.csv --source "New deterministic synthetic dataset"
```

This deliberately uses realistic-but-fictional categories/status proportions, correct fractional discounts, reproducible dates, no name/email generation, and valid reorder records. It refuses to overwrite an existing input.

## Power BI report build

Open [`powerbi/AnalytIQ.pbip`](powerbi/AnalytIQ.pbip) **from a full local clone or extracted ZIP** in a current Windows Power BI Desktop release, then select **Refresh**. The project contains 3 pages (executive, categories/segments, operations), 21 visual definitions, 13 DAX measures, an import model and a Date relationship. Its default Power Query source embeds the bundled sanitized synthetic CSV; optionally set the DataFilePath parameter to a local Power BI-ready CSV.

The [Power BI implementation guide](docs/powerbi.md) includes open/refresh steps, independent rebuild instructions and a verification checklist. The PBIR definition passed Microsoft's official static validation (0 errors, 0 warnings). The Windows Desktop screenshots above show all three rendered report pages, slicer-filtered views and unfiltered headline KPIs consistent with the recomputed snapshot at displayed precision. Desktop execution and refresh were not independently automated on Linux, and a separate `.pbix` export has not been verified. The browser and Streamlit dashboards are separate previews.

## What was improved

- Replaced hard-coded paths, stale notebook outputs, duplicate cells, and the mismatched Discount (%) column reference with a clean workflow.
- Enforced one order per row, non-null required fields, dates, allowed statuses, finite numeric values, non-negative quantities, and profit reconciliation. Invalid inputs fail with a clear diagnostic rather than disappearing.
- Added SQL parity checks, deterministic sample generation, separate all-status and delivered-only recorded sales measures, reusable modules, and dashboard tests.
- Preserved the original aggregate results and separated the corrected generator from the historical snapshot. No customer names, supplier emails or raw IDs are included.

## Repository structure

```text
app.py                                  # Interactive Streamlit dashboard
analytiq/                               # Validated ETL, metrics, synthetic generator
notebooks/superstore_eda.ipynb            # Reproducible EDA
sample_data/                            # Sanitized synthetic snapshot + Power BI fact
reports/original_snapshot.json          # Aggregate results
sql/analysis.sql                        # Business analysis queries
docs/                                   # Desktop screenshots, data contract, preview and Power BI build
tests/                                  # Data integrity, generator, UI and native definitions
powerbi/                                # Native PBIP/PBIR report + TMSL semantic model
```

## Limitations

This is a practice portfolio project, not a real business system. Currency is unspecified in the source; status and pricing values are synthetic. Do not infer service quality, seasonality, causal relationships, inventory gaps or customer behavior from the historical generator's random output. Stock rows are not unique SKU inventory, and order-to-ship time is not delivery time.
