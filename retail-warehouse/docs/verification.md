# AnalytiQ 3.0 — verified local and cloud evidence

**Actual source:** UCI Online Retail, Daqing Chen, DOI 10.24432/C5BW33. License [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). The pinned official archive SHA-256 is in docs/source_manifest.json (the preparation command generates data/source/manifest.json). We processed 541,909 original workbook rows in 13 genuine monthly partitions, not a generated toy dataset. The dataset is historical; the operational SQLite replay is a local simulation of upstream ingestion.

## Results
- Bronze = 541,909; Silver = 541,909; Gold fact = 541,909; daily-country aggregate reconciles to 541,909. No structurally invalid source rows by the chosen rules. Duplicate candidates (5,268) were retained; 135,080 missing customer-ID lines remain unknown; 2,515 zero-price lines remain zero; two other adjustment lines were explicitly excluded from booked sales/net totals.
- Gross positive booked value GBP 10,666,684.5440; cancellation GBP 896,812.4900; net GBP 9,769,872.0540. Other adjustment amount GBP -22,124.1200 kept separately. 19,960 sale invoices and 4,338 known sale customers. No profit, delivery, or real retailer accounting revenue claim.
- **5 functional tests** passed: batch idempotence, exact duplicate-candidate retention, quarantine and exact fixed-point values, atomic rollback after controlled failure, repeat successful reload, source checksum mismatch, lake tamper, next/no-op export.
- **35 independent checks** passed: source partition hashes and count, independent Python full-source metrics, row-id uniqueness, star references, canonical actual product labels, OLTP count, external full report CSV checksum / line count, visual field bindings, five relationships.
- **Actual local Apache Spark 4.3.0** independently read all source rows, applied quality/classification, and verified 12 aggregate checks matching the DuckDB warehouse. Not a Databricks run.
- Actual process scheduler executed two historical batches in an isolated runtime, total 77,628 source/gold lines. A daily Windows Task Scheduler registration script is supplied but has not been run on Windows.
- **28 Microsoft schema-bound PBIR/PBIP files** passed with 0 violations, 19 visual definitions and 14 DAX measures. The repaired native model imports the full verified external CSV, with case-safe product keys. Native Windows refresh, five-context DAX checks, and France slicer checks passed; see native_validation.md.
- Browser rendered the actual Gold-derived HTML dashboard on desktop and checked mobile document width. It is not a native Power BI screenshot.
- Actual Gold star schema and DuckDB Parquet checks are local. Snowflake student-trial uploader ran successfully and the cloud-backed Desktop report matched ten DAX comparisons; no cloud ADF, Databricks workspace, or Power BI Service refresh was executed.

For the publication build, the official archive was freshly prepared, the full local pipeline rerun, and 5/5 tests and 35/35 checks passed using the repaired BIM template. The separate native Desktop evidence is linked above.

Evidence: [functional tests](automated_test_results.txt) · [independent validation](validation.json) · [Spark parity](spark_validation.json) · [scheduler](scheduler_evidence.json) · [Microsoft schema](microsoft_schema_validation.json) · [UAT](uat_expected.csv) · [actual warehouse manifest](warehouse_manifest.json) · [portable preview](warehouse_dashboard.html).
