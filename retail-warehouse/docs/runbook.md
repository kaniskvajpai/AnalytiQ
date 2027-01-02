# Runbook

## First run
- New clone; Python 3.12/3.13; prepare official source archive as described in README, then RUN_RETAIL.bat.
- Inspect artifacts/current/dashboard.html and native AnalytiQ_Retail.pbip.
- Inspect runtime/operational_replay.sqlite, runtime/lake/bronze/, runtime/retail.duckdb, artifacts/runs/<run_id>/manifest.json. Logs contain only data metrics.
- Current export is reproducible; the generated 64 MB CSV is not committed. Run retail.configure_powerbi on Windows before opening the PBIP template, or set DataFilePath in an already-saved model.

## Incremental demo
Use DEMO_TWO_BATCHES.bat to run a genuine two-increment scheduler on the isolated historical replay directory; on the first run it loads Dec 2010 (42,481 rows) and Jan 2011 (35,147) = 77,628. Later runs process subsequent unused months. REFRESH_NEXT.bat processes one further historical month. Already loaded source checksum is skipped; the same full dataset is not appended twice.

Optional daily registration, from VS Code **PowerShell** in the project folder:
.\Register-Refresh.ps1 -At "08:00"
If local execution policy blocks it, review the script and run under a policy your machine permits; do not bypass security policies. Review task in Task Scheduler. To stop it, disable or unregister AnalytiQ-Retail-Historical-Refresh yourself. It launches only when the user's machine can run, and writes runtime/replay_demo/scheduler.log; it does not fetch new retailer data or publish Power BI online. Native Windows task registration remains unverified.

## Failure recovery
If a source checksum changes, restore the pinned data input. A failed transactional DuckDB load does not partially commit, and retries reuse the verified local operational/lake source. Previous successful export stays available. If warehouse commit succeeded but export failed, run .venv\Scripts\python.exe -m retail.pipeline export to regenerate the current export without reloading any batch. A stale refresh.lock must be removed only after confirming no process is running. DuckDB file access must be coordinated; no concurrent BI refresh during ETL writes.

## Verification
After full load, VERIFY_RETAIL.bat runs functional tests and independent verification. Optional actual PySpark parity: install Java 17+ or Java 21 and .venv\Scripts\python.exe -m pip install -r requirements-spark.txt then .venv\Scripts\python.exe -m retail.spark_check; Spark dependency is large and not needed for normal runtime. Development Spark 4.3.0 local[2] verified independently. To inspect full native DAX results see powerbi.md.

## Cloud
See cloud/README.md for optional Snowflake free-trial activation of the verified Gold mart. Snowflake trial Gold load and native Power BI connection were verified on 2 January 2027; no payment method required. ADF/Databricks/Power BI Service require real authorized tenant access and are not marked as deployed.
