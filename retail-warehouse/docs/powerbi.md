# Native Power BI Desktop

The checked-in report template contains three pages, 19 visual definitions, 14 DAX measures and five dimension relationships. It uses a generated external Gold CSV instead of an embedded compressed fact table. The original native import hit a case-insensitive product-code collision; the corrected model encodes the exact UTF-8 source product code as a hexadecimal key, preserving case variants and the raw display code.

1. Run the full pipeline, then `python -m retail.configure_powerbi` using the local project Python on Windows. This sets the absolute CSV path in the shipped BIM template. It does not start Power BI. Do not commit the resulting machine-specific path.
2. Open `powerbi_retail/AnalytiQ_Retail.pbip` in Power BI Desktop. Keep the adjacent report and semantic-model folders together.
3. If the report was already saved and converted to TMDL, use Home → Transform data → Manage Parameters. Set DataFilePath to the complete absolute path to `artifacts/current/retail_for_powerbi.csv`, leave WarehouseConnection blank, then Close & Apply → Refresh.
4. For historical replay, use the corresponding replay CSV instead. For a full data verification, use the full warehouse path again.
5. In DAX Query View, execute [uat_compare.dax](uat_compare.dax) against the full data and compare with [uat_expected.csv](uat_expected.csv) (integer units; convert GBP appropriately). The verified manual query is [native_cloud_uat.dax](native_cloud_uat.dax).

The local CSV import, 10 DAX comparisons and five France slicer headline values ran successfully on Windows on 2 Jan 2027. The separate cloud-backed copy was saved as a PBIX locally and loaded from Snowflake, then the ten comparisons passed. This repository includes source definitions and the cloud M template, not that local binary or account details.

Optional direct local DuckDB ODBC import requires the official 64-bit driver and a DSN using the matching database access mode. Set WarehouseConnection to `dsn=YourDSN`. This optional path is not independently Windows-tested. Do not refresh BI concurrently with an ETL writer.

For Snowflake, save a copy of the local report and follow [cloud setup](../cloud/README.md). For Power BI Service, publication and scheduled refresh require a separately authorized workspace, applicable license and data-source credentials. Neither has been configured or claimed.
