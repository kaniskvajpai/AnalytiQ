# Native Windows and Snowflake evidence — 2 January 2027

Validated on the project owner's Windows machine: ETL launcher, corrected PBIP refresh (local CSV), Windows verifier, Snowflake connector upload, and a separately saved cloud-connected PBIX. Account-specific identifiers, passwords, and row-level customer data are not included in this public repository.

## Cloud warehouse

Uploader returned `status: reconciled`, with six Gold tables and a BI view. Exact integer amounts in 1/10,000 GBP:

| Check | Reconciled value |
|---|---:|
| Rows | 541909 |
| Gross_4dp | 106666845440 |
| Cancel_4dp | 8968124900 |
| Net_4dp | 97698720540 |

The uploader independently reconciled the view with its Gold fact. In Snowsight, DESCRIBE VIEW returned 14 columns. The Power Query preview of that view returned 15 columns after the product-key transform. Close & Apply successfully refreshed all report tables. All three pages rendered.

## Actual native Power BI screenshots

![Retail overview, cloud import](screenshots/powerbi-cloud-overview.png)

![Markets and products, cloud import](screenshots/powerbi-cloud-markets.png)

![Cancellation and data quality, cloud import](screenshots/powerbi-cloud-quality.png)

## Native DAX

The same query was run on both local and Snowflake-backed report copies. The five results, displayed to GBP cents, matched the independent warehouse expectations exactly.

| Filter context | Recorded lines | Net booked GBP |
|---|---:|---:|
| All | 541909 | 9769872.05 |
| UK | 495478 | 8209930.48 |
| France | 8557 | 197403.90 |
| November 2011 | 84711 | 1461756.25 |
| UK + November 2011 | 78640 | 1282805.78 |

![Native DAX query results displaying all five contexts](screenshots/powerbi-cloud-dax.png)

The native DAX query measured 29.7 ms in that imported model. This is Desktop DAX execution against an imported snapshot, not Snowflake end-to-end query latency or a load test. No Power BI Service publication, cloud scheduled refresh or production ERP integration is claimed.
