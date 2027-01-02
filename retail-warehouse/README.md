# AnalytiQ 3.0 | Retail Data Warehouse & BI

**Python · SQLite · Apache Parquet · DuckDB · PySpark · Snowflake · Power BI (M/DAX)**

A reproducible batch data engineering and business intelligence project using **541,909 real historical transaction lines** from a UK online retailer. It answers which markets and product codes contribute booked value, how cancellations change that value, and where data quality limits the interpretation.

## Architecture

```mermaid
flowchart LR
    A[UCI Online Retail workbook] --> B[Monthly Parquet extracts]
    B --> C[SQLite OLTP replay]
    C --> D[Immutable Parquet landing]
    D --> E[DuckDB Bronze / Silver / Gold]
    E --> F[Verified star schema and BI CSV]
    F --> G[Power BI Desktop - local]
    F --> H[Snowflake trial - 6 Gold tables]
    H --> I[BI_RETAIL view]
    I --> J[Power BI Desktop - cloud import]
    B --> K[Independent PySpark validation]
    K -. parity .-> E
```

The historical source replay is a simulation of ingestion, not a live retailer ERP connection. PySpark ran locally, not on Databricks. Snowflake is an actual student-trial cloud warehouse; the report was refreshed from that warehouse in native Windows Desktop. It is not a published Power BI Service endpoint or a continuously running cloud pipeline.

## Reconciled results

| Metric | Verified value |
|---|---:|
| Historical transaction lines | 541,909 |
| Monthly partitions | 13 |
| Gross booked value | £10,666,684.54 |
| Cancellation value | £896,812.49 |
| Net booked value | £9,769,872.05 |
| Distinct qualifying sale invoices | 19,960 |
| Known sale customers | 4,338 |

Money is accumulated in exact integer units of 1/10,000 GBP before formatting. Booked value is a transaction proxy, not audited revenue, profit or realized cash flow. 5,268 exact duplicate candidates were retained rather than guessed away; 135,080 lines have missing customer keys; 2,515 zero-price lines and two other adjustment lines remain explicit. Zero structurally invalid rows under the documented rules.

## Actual report

![Native Snowflake-backed retail overview in Power BI Desktop](docs/screenshots/powerbi-cloud-overview.png)

[Markets & products](docs/screenshots/powerbi-cloud-markets.png) · [Cancellation & data quality](docs/screenshots/powerbi-cloud-quality.png) · [DAX reconciliation](docs/screenshots/powerbi-cloud-dax.png) · [Warehouse HTML preview](docs/warehouse_dashboard.html)

## Reproduce locally

Python 3.12 recommended; Python 3.13 also used successfully on Windows. No cloud account is necessary for this path.

1. Download the ZIP from the [official UCI Online Retail source](https://archive.ics.uci.edu/dataset/352/online-retail). Keep the ZIP (do not unzip it) at `input/uci/online_retail.zip` within this folder. The script verifies its SHA-256 and workbook headers.
2. Run the following from this folder in PowerShell:

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m retail.prepare
.\RUN_RETAIL.bat
.\VERIFY_RETAIL.bat
.\.venv\Scripts\python.exe -m retail.configure_powerbi
```

If using an existing Python 3.13 installation, create the environment with that interpreter instead. On Linux/macOS replace the Python path with `.venv/bin/python` and use `python -m retail.pipeline all`, `python -m unittest discover -s tests -v`, and `python -m retail.verify`. Run the configure command on Windows before opening the native PBIP. After successful ETL, open `artifacts/current/dashboard.html` in a browser. A fresh source preparation is required only once. Repeated batch loads skip verified identical partitions.

The report source is [Power BI Project](powerbi_retail/AnalytiQ_Retail.pbip). The portable CSV is generated locally; no embedded payload, personal account URL, saved credentials, generated customer-level records, cached PBIX, runtime DB or raw workbook is committed. The checked-in template uses the corrected case-sensitive product-key design; the validated Windows copy was saved as TMDL/PBIX locally. See [Power BI guide](docs/powerbi.md) for updating the CSV path if the report is already saved in TMDL.

## Verified cloud connection

The optional Snowflake extension actually ran on 2 January 2027. It uploads an immutable checked run to six Gold tables, reconciles counts and exact sums, creates a report view and verifies the view before printing `reconciled`. Native Power BI imported that view and all ten DAX comparisons (two metrics across five contexts) matched the local warehouse. Use [the cloud runbook](cloud/README.md) to reproduce with your own account, not the project owner's trial.

## Verification

- 5/5 functional pipeline tests and 35/35 independent source/warehouse/model checks in native Windows.
- 12/12 independently computed local PySpark aggregate checks; 28 Microsoft JSON schema-bound files checked, zero violations.
- Native Power BI local CSV refresh and France slicer passed; cloud-backed Power BI Desktop report refreshed and 10/10 DAX values matched.
- See [evidence and scope](docs/verification.md), [native cloud validation](docs/native_validation.md), [expected DAX values](docs/uat_expected.csv), [architecture](docs/architecture.md), [KPI definitions](docs/kpi_catalog.md) and [runbook](docs/runbook.md).

## Source attribution and scope

Chen, D. (2015). *Online Retail* [Dataset]. UCI Machine Learning Repository. [DOI: 10.24432/C5BW33](https://doi.org/10.24432/C5BW33), [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Records cover 1 December 2010–9 December 2011; the last month is partial. Source preparation partitions by month, preserves Excel row provenance, scales GBP and replaces raw customer numbers with deterministic tokens (pseudonymization, not guaranteed anonymity). The source archive is not redistributed. This is an academic/portfolio reference implementation, not a live commercial deployment.
