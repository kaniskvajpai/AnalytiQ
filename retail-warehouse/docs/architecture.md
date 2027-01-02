# Data engineering and analytics architecture

## Source and batch lifecycle

The workbook from UCI contains 541,909 anonymized transaction-line records. retail.prepare checks the pinned download archive SHA-256 before converting the workbook into 13 compressed Parquet month files. The source manifest records the original archive URL, license, checksum and whole-partition checksums. The UCI workbook has no unique line-item ID; original workbook row number is stable only for this exact edition.

1. **Operational replay.** For each historical month, publish the immutable source rows to a local SQLite transactions table. The SQLite primary key is source_row; extraction uses SQL and a month partition. This is a historical OLTP-style replay, not an actual merchant system.
2. **Landing lake.** Extracted rows are written to runtime/lake/bronze/YYYY-MM.parquet with a checksum; existing files must match the source, including field values. The landed file is read to populate DuckDB Bronze.
3. **Bronze / Silver.** Bronze persists extracted rows, original partition checksum and UTC load time. Silver checks invoice, stock code, timestamp, country, integer quantity and price; structurally invalid lines are quarantined. Missing customer/description and duplicate candidates are explicitly flagged, not arbitrarily dropped. A signed amount is integer quantity times exact price in 1/10000 GBP.
4. **Gold.** FactRetailLine uses source-row grain and five dimensions: date, product, country, customer, line kind. The product label is the most frequent source label among eligible sale lines, then all occurrences and lexical tie-break, with source code fallback. Warehouse also materializes day-country additive booked values. The batch transaction applies Bronze/Silver/Gold and updates the verified ledger together. No partial warehouse commit on failure; landed partition and operational replay remain available to retry.
5. **Downstream BI.** Full data in the fact and dimensions is reconciled, Parquet re-read independently with DuckDB, and an immutable run timestamp plus SHA-256 manifest is saved. The portable fact extract is atomically replaced on successful export; refresh BI after the ETL job succeeds, not while it writes. Optional DuckDB ODBC imports the fact from the real warehouse.
6. **Independent checks.** Python independently aggregates source records and checks totals. Actual local Apache Spark separately classifies lines with PySpark, checks full 541,909-row totals and duplicate candidates. This is local Spark, not a Databricks cluster.
7. **Scheduling.** The bounded CLI scheduler actually processed the first two historical month batches (77,628 lines), and a daily Windows Task Scheduler task is provided. If all source partitions are loaded it intentionally no-ops; no fake new live data.

## Grain and keys
- Bronze/Silver: one source row, PK source_row.
- Gold fact: one eligible source row, PK line_id. Date key YYYYMMDD; product, country, customer (nullable), line kind dimensions. Natural/pseudonymous dimension keys are stable; identical source row is not a unique business invoice.
- Gold day-country aggregate: day×country; additive booked amount and line counts, never sum distinct customer or invoice counts across periods.
- Full model: 14 measures with one-direction star relationships. Actual source does not contain costs, profit, warehouse fulfilment or customer names.

## Integrity and operations
Partition ledger unique on period. Reprocessing an identical checksum is a successful skip; changed existing partition or lake tamper fails closed. Source ledger and lake track immutable month content. A single-process file lock prevents concurrent local writers; after abnormal termination remove a stale lock only after checking no active pipeline. No automatic raw data deletion; the previous successful BI CSV is kept on failure. User should not modify a published run. Cloud trial upload is separated and was executed successfully on 2 January 2027; see native_validation.md.
