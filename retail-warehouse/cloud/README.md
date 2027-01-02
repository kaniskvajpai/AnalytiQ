# Snowflake Gold warehouse integration

The local historical ETL is complete without a cloud account. On January 2, 2027, an authorized Snowflake student trial was used to upload six Gold tables and create the BI_RETAIL view. Reconciliation matched 541,909 lines and exact integer totals; a separate Power BI Desktop import from the view passed the five-context DAX query. Evidence is in [native_cloud_validation](../docs/native_validation.md).

This is a **real cloud Gold load**, not an Azure Data Factory pipeline, Databricks cluster, Power BI Service publication or always-on production system. Local Python handles incremental batches; local Apache Spark independently checks source parity.

## Reproduce in your own authorized trial

Confirm the trial has credits and no payment method; do not upgrade or register billing just to run this demo. Use a small isolated warehouse. From a role with lab warehouse creation rights, in Snowflake:

```sql
CREATE WAREHOUSE IF NOT EXISTS ANALYTIQ_XS
  WAREHOUSE_SIZE = 'XSMALL'
  AUTO_SUSPEND = 60
  AUTO_RESUME = TRUE
  INITIALLY_SUSPENDED = TRUE;
SHOW WAREHOUSES LIKE 'ANALYTIQ_XS';
SELECT CURRENT_ORGANIZATION_NAME() || '-' || CURRENT_ACCOUNT_NAME();
```

Run the full local pipeline and verifier first. From the project folder (Windows PowerShell):

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements-snowflake.txt
$account = Read-Host "Snowflake account identifier"
$user = Read-Host "Snowflake username"
.\.venv\Scripts\python.exe -m cloud.publish_snowflake --account $account --user $user --warehouse ANALYTIQ_XS --role SYSADMIN --confirm-unbilled-trial
```

Use SYSADMIN only for an isolated authorized trial; in a managed account use a dedicated load role with narrowly scoped permissions. The script prompts locally for a hidden password; optionally use `--totp` if required or `--authenticator externalbrowser` for configured SSO. Never paste passwords or tokens into source code. Authentication requirements depend on the account policy; do not weaken them. The uploader verifies each local Gold Parquet checksum, uses an isolated database and new run schema, validates counts and monetary sums, and refuses to overwrite an existing schema. If a partial run exists, inspect it instead of silently dropping it. Six tables: FACT_RETAIL_LINE, DIM_DATE, DIM_PRODUCT, DIM_COUNTRY, DIM_CUSTOMER, DIM_LINE_KIND.

After successful upload, use the database and RUN schema printed by the uploader in the `SHOW TABLES` and `SELECT COUNT(*)` queries. Run `DESCRIBE VIEW ...BI_RETAIL`. A count of 541,909 and correct totals indicates the full historical snapshot is present.

## Connect Power BI Desktop

Save a separate PBIX copy of the working local report. In Transform data → FactRetail → Advanced Editor, replace the M query with [factretail_snowflake.pq](factretail_snowflake.pq), substituting your own server, warehouse, schema and authorized role. Power BI uses its native Snowflake connector with Import mode. No secret is in the M query; enter credentials only in Power BI. In a managed account, grant the BI role USAGE on warehouse/database/schema and SELECT on the view, rather than giving it warehouse administration rights. Close & Apply and refresh; check [native_cloud_uat.dax](../docs/native_cloud_uat.dax). If native auth fails, use an authentication method supported by the account's security policy.

Official references: [Snowflake trials](https://docs.snowflake.com/en/user-guide/admin-trial-account), [warehouse controls](https://docs.snowflake.com/en/user-guide/warehouses-overview), [Power Query Snowflake connector](https://learn.microsoft.com/en-us/power-query/connectors/snowflake).
