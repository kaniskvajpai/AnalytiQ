# AnalytiQ | Retail Data Warehouse & BI

**Version 3.0 · Real historical retail data · Verified Snowflake + Power BI integration**

An end-to-end batch data engineering and analytics portfolio project. Processed **541,909** historical UK online retail transaction lines through an incremental warehouse and reconciled local and cloud reporting.

[**Live dashboard demo**](https://kaniskvajpai.github.io/AnalytiQ/) · [**Project source and reproduction guide**](retail-warehouse/README.md) · [Architecture](retail-warehouse/docs/architecture.md) · [Cloud integration](retail-warehouse/cloud/README.md) · [Validation evidence](retail-warehouse/docs/native_validation.md)

## Retail performance

| Verified KPI | Value |
|---|---:|
| Gross booked value | £10,666,684.54 |
| Cancellations | £896,812.49 |
| Net booked value | **£9,769,872.05** |
| Qualifying sale invoices | 19,960 |
| Known sale customers | 4,338 |

[View the full generated warehouse dashboard](retail-warehouse/docs/screenshots/AnalytiQ_Retail_Warehouse.png) · [Open the portable HTML dashboard](retail-warehouse/docs/warehouse_dashboard.html)

## Data engineering workflow

```mermaid
flowchart LR
    A[Historical UCI source] --> B[SQLite OLTP replay]
    B --> C[Parquet landing]
    C --> D[DuckDB Bronze / Silver / Gold]
    D --> E[Verified Gold star]
    E --> F[Snowflake cloud warehouse]
    E --> G[Local Power BI]
    F --> H[Power BI via cloud import]
    A --> I[Independent PySpark validation]
    I -. checks .-> D
```

- Incremental monthly loads, immutable partition checksums, transaction rollback, repeat-safe runs and persisted reconciliation.
- Gold fact with five dimensions, exact fixed-point amounts and explicit data quality flags.
- Snowflake student-trial load with six tables and a reconciled BI view, connected to native Power BI Desktop.
- 5/5 pipeline tests, 35/35 independent checks, 12/12 local PySpark checks, and 10/10 Snowflake-backed native DAX comparisons.

## Power BI Desktop (actual cloud-connected report)

**Retail overview**

![Retail overview from Snowflake-backed Power BI](retail-warehouse/docs/screenshots/powerbi-cloud-overview.png)

**Markets and products**

![Markets and products from Snowflake-backed Power BI](retail-warehouse/docs/screenshots/powerbi-cloud-markets.png)

**Cancellations and data quality**

![Cancellations and data quality from Snowflake-backed Power BI](retail-warehouse/docs/screenshots/powerbi-cloud-quality.png)

**Native DAX reconciliation**

![Actual DAX query results: five filter contexts, ten matching values](retail-warehouse/docs/screenshots/powerbi-cloud-dax.png)

## Reproduce

Clone the repository and enter [`retail-warehouse/`](retail-warehouse/). Follow the [quick start](retail-warehouse/README.md) to download the official UCI source, construct monthly Parquet partitions, run the ETL, verify results and open the Power BI project. The Snowflake extension is optional, requires your own authorized trial account, and does not use the project owner's credentials.

Tech: Python, SQLite, PyArrow, Apache Parquet, DuckDB, SQL, PySpark (local), Snowflake, Power BI Desktop, Power Query M, DAX.

**Source:** Chen, D. (2015). *Online Retail*. UCI Machine Learning Repository. [DOI 10.24432/C5BW33](https://doi.org/10.24432/C5BW33), [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/).

**Scope:** historical transaction replay, not live ERP access or commercial deployment. Booked value is not audited revenue or profit. No Power BI Service public publication, scheduled cloud refresh, or Azure/Databricks deployment is claimed. No raw customer-level data or cloud credentials are committed.

## Legacy release

The earlier synthetic Superstore/Streamlit project remains intact in the repository root. Its original documentation is [here](README_SYNTHETIC.md). The real-data warehouse is maintained separately under `retail-warehouse/`; do not mix their metrics.
