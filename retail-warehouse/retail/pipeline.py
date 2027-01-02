"""Incremental OLTP historical replay → immutable bronze → silver → star schema → BI export."""
from __future__ import annotations
import argparse,calendar,datetime as dt,hashlib,json,os,sqlite3,time,uuid,sys
from pathlib import Path
from contextlib import contextmanager,closing
import duckdb,pyarrow as pa,pyarrow.parquet as pq
from retail.prepare import SCHEMA,SOURCE,sha
ROOT=Path(__file__).resolve().parents[1]
RUNTIME=ROOT/"runtime";ARTIFACTS=ROOT/"artifacts"
DDL=(ROOT/"sql/warehouse.sql").read_text()
def now():return dt.datetime.now(dt.timezone.utc).replace(tzinfo=None)
def stamp():return dt.datetime.now(dt.timezone.utc).isoformat()
def json_default(v):
    if hasattr(v,"isoformat"):return v.isoformat()
    return str(v)
def atomic_text(p,text):
    p.parent.mkdir(parents=True,exist_ok=True)
    tmp=p.with_name(p.name+"."+uuid.uuid4().hex+".tmp");tmp.write_text(text,encoding="utf-8");os.replace(tmp,p)
def query(c,sql,params=()):
    r=c.execute(sql,params);cols=[x[0] for x in r.description];return [dict(zip(cols,x)) for x in r.fetchall()]
@contextmanager
def lock(runtime):
    runtime.mkdir(parents=True,exist_ok=True);p=runtime/"refresh.lock"
    try:fd=os.open(p,os.O_CREAT|os.O_EXCL|os.O_WRONLY)
    except FileExistsError:raise RuntimeError("Refresh locked. Another refresh may be active; inspect/remove stale lock manually only after confirming.")
    try:
        os.write(fd,str(os.getpid()).encode());os.close(fd);yield
    finally:
        p.unlink(missing_ok=True)
def source_manifest(source:Path):
    m=json.loads((source/"manifest.json").read_text())
    periods=[p["period"] for p in m["partitions"]]
    if len(periods)!=len(set(periods)) or sum(p["rows"] for p in m["partitions"])!=m["rows"]:raise ValueError("Invalid source partition manifest")
    return m
def source_db(runtime):
    c=sqlite3.connect(runtime/"operational_replay.sqlite")
    c.execute("PRAGMA journal_mode=WAL")
    c.executescript("""CREATE TABLE IF NOT EXISTS transactions(source_row INTEGER PRIMARY KEY,period TEXT NOT NULL,invoice_no TEXT,stock_code TEXT,description TEXT,quantity INTEGER,invoice_ts TEXT,unit_price_4dp INTEGER,customer_token TEXT,country TEXT);
    CREATE INDEX IF NOT EXISTS period_idx ON transactions(period);
    CREATE TABLE IF NOT EXISTS published_batch(period TEXT PRIMARY KEY,sha256 TEXT,rows INTEGER);""")
    return c
def publish_and_extract(runtime,source,part):
    """Populate an OLTP-style local historical replay (not real carrier/ERP access). Extract via SQL."""
    p=source/part["file"]
    if p.parent.resolve()!=source.resolve() or sha(p)!=part["sha256"]:raise ValueError("Source partition hash mismatch")
    with closing(source_db(runtime)) as c:
        existing=c.execute("SELECT sha256,rows FROM published_batch WHERE period=?",(part["period"],)).fetchone()
        if existing and existing!=(part["sha256"],part["rows"]):raise ValueError("Operational replay partition changed")
        if not existing:
            rows=pq.read_table(p,schema=SCHEMA).to_pylist()
            if len(rows)!=part["rows"] or any(x["period"]!=part["period"] for x in rows):raise ValueError("Partition rows mismatch")
            with c:
                c.executemany("INSERT INTO transactions VALUES(?,?,?,?,?,?,?,?,?,?)",
                    [(x["source_row"],x["period"],x["invoice_no"],x["stock_code"],x["description"],x["quantity"],x["invoice_ts"].isoformat(sep=" ") if x["invoice_ts"] else None,x["unit_price_4dp"],x["customer_token"],x["country"]) for x in rows])
                c.execute("INSERT INTO published_batch VALUES(?,?,?)",(part["period"],part["sha256"],part["rows"]))
        names=SCHEMA.names
        result=[]
        for r in c.execute("SELECT "+",".join(names)+" FROM transactions WHERE period=? ORDER BY source_row",(part["period"],)):
            row=dict(zip(names,r));row["invoice_ts"]=dt.datetime.fromisoformat(row["invoice_ts"]) if row["invoice_ts"] else None;result.append(row)
        if len(result)!=part["rows"]:raise ValueError("Operational extract count mismatch")
    return pa.Table.from_pylist(result,schema=SCHEMA)
def load(c,runtime,source,part,fail_after_silver=False):
    period=part["period"];run=uuid.uuid4().hex[:16];started=now()
    c.execute("INSERT INTO ops.run_log VALUES(?,?,?,NULL,'RUNNING',NULL,NULL,NULL,NULL,NULL)",(run,period,started))
    try:
        p=source/part["file"]
        if p.parent.resolve()!=source.resolve() or sha(p)!=part["sha256"]:raise ValueError("Source partition hash mismatch")
        old=c.execute("SELECT sha256,source_rows FROM ops.loaded_batches WHERE period=?",(period,)).fetchone()
        if old:
            if old!=(part["sha256"],part["rows"]):raise ValueError("Previously loaded partition changed")
            c.execute("UPDATE ops.run_log SET finished_at=?,status='SKIPPED',source_rows=?,message='Same verified batch already loaded' WHERE run_id=?",(now(),part["rows"],run))
            return {"period":period,"status":"skipped","rows":0}
        data=publish_and_extract(runtime,source,part)
        landing=runtime/"lake"/"bronze";landing.mkdir(parents=True,exist_ok=True);landed=landing/f"{period}.parquet"
        if landed.exists():
            if not pq.read_table(landed,schema=SCHEMA).equals(data):raise ValueError("Existing lake partition differs from operational extract")
        else:
            tmp=landed.with_suffix(".tmp");pq.write_table(data,tmp,compression="zstd");os.replace(tmp,landed)
        lake_hash=sha(landed);c.register("incoming",pq.read_table(landed,schema=SCHEMA))
        c.execute("BEGIN")
        try:
            c.execute("INSERT INTO bronze.transactions SELECT *,?,? FROM incoming",(part["sha256"],now()))
            # Keep all exact duplicate candidates; no line ID in UCI, so removing could delete genuine repeated invoice rows.
            c.execute("""CREATE OR REPLACE TEMP VIEW classified AS SELECT *,
             CASE WHEN invoice_no IS NULL OR trim(invoice_no)='' THEN 'missing_invoice'
             WHEN stock_code IS NULL OR trim(stock_code)='' THEN 'missing_stock'
             WHEN invoice_ts IS NULL THEN 'invalid_timestamp'
             WHEN country IS NULL OR trim(country)='' THEN 'missing_country'
             WHEN quantity IS NULL OR quantity=0 THEN 'invalid_quantity'
             WHEN unit_price_4dp IS NULL THEN 'missing_price' ELSE NULL END AS reject_reason,
             CASE WHEN unit_price_4dp=0 THEN 'zero_price'
             WHEN quantity>0 AND unit_price_4dp>0 AND upper(left(invoice_no,1))<>'C' THEN 'sale'
             WHEN quantity<0 AND unit_price_4dp>0 AND upper(left(invoice_no,1))='C' THEN 'cancellation'
             ELSE 'adjustment' END AS line_kind,
             row_number() OVER(PARTITION BY invoice_no,stock_code,description,quantity,invoice_ts,unit_price_4dp,customer_token,country ORDER BY source_row)>1 AS duplicate_candidate
             FROM incoming""")
            c.execute("INSERT INTO silver.quarantine SELECT source_row,period,reject_reason FROM classified WHERE reject_reason IS NOT NULL")
            c.execute("""INSERT INTO silver.lines SELECT source_row,period,invoice_no,stock_code,description,quantity,invoice_ts,unit_price_4dp,customer_token,country,
                 quantity*unit_price_4dp,line_kind,duplicate_candidate,customer_token IS NULL,description IS NULL OR trim(description)=''
              FROM classified WHERE reject_reason IS NULL""")
            if fail_after_silver:raise RuntimeError("Controlled failure after silver; transaction rolled back")
            c.execute("""INSERT INTO gold.fact_retail_line
              SELECT source_row,CAST(strftime(invoice_ts,'%Y%m%d') AS INTEGER),period,invoice_no,stock_code,country,customer_token,line_kind,quantity,amount_4dp,
                     CASE WHEN line_kind='sale' THEN amount_4dp ELSE 0 END,
                     CASE WHEN line_kind='cancellation' THEN -amount_4dp ELSE 0 END,
                     CASE WHEN line_kind IN ('sale','cancellation') THEN amount_4dp ELSE 0 END,duplicate_candidate
              FROM silver.lines WHERE period=?""",(period,))
            c.execute("""INSERT INTO gold.dim_product
               WITH touched AS (SELECT DISTINCT stock_code FROM silver.lines WHERE period=?),
               label_counts AS (SELECT s.stock_code,trim(s.description) label,count(*) FILTER(WHERE s.line_kind='sale') sale_uses,count(*) occurrences
                 FROM silver.lines s JOIN touched t USING(stock_code) WHERE nullif(trim(s.description),'') IS NOT NULL GROUP BY s.stock_code,trim(s.description)),
               preferred AS (SELECT stock_code,label FROM label_counts QUALIFY row_number() OVER(PARTITION BY stock_code ORDER BY sale_uses DESC,occurrences DESC,label)=1)
               SELECT t.stock_code,coalesce(p.label,t.stock_code) FROM touched t LEFT JOIN preferred p USING(stock_code)
               ON CONFLICT(product_code) DO UPDATE SET product_label=excluded.product_label""",(period,))
            c.execute("INSERT INTO gold.dim_country SELECT DISTINCT country,country FROM silver.lines WHERE period=? ON CONFLICT DO NOTHING",(period,))
            c.execute("INSERT INTO gold.dim_customer SELECT DISTINCT customer_token FROM silver.lines WHERE period=? AND customer_token IS NOT NULL ON CONFLICT DO NOTHING",(period,))
            c.execute("""INSERT INTO gold.dim_date SELECT CAST(strftime(day,'%Y%m%d') AS INTEGER),CAST(day AS DATE),year(day),month(day),strftime(day,'%Y-%m')
              FROM generate_series((SELECT min(CAST(invoice_ts AS DATE)) FROM silver.lines),(SELECT max(CAST(invoice_ts AS DATE)) FROM silver.lines),INTERVAL 1 DAY) t(day)
              ON CONFLICT DO NOTHING""")
            c.execute("""INSERT INTO gold.daily_country SELECT date_key,country_key,period,count(*),sum(gross_4dp),sum(cancel_4dp),sum(net_4dp),
                sum(CASE WHEN line_kind='adjustment' THEN amount_4dp ELSE 0 END),count(*) FILTER(WHERE customer_key IS NULL)
                 FROM gold.fact_retail_line WHERE period=? GROUP BY date_key,country_key,period""",(period,))
            bronze=c.execute("SELECT count(*) FROM bronze.transactions WHERE period=?",(period,)).fetchone()[0]
            silver,ssum=c.execute("SELECT count(*),coalesce(sum(amount_4dp),0) FROM silver.lines WHERE period=?",(period,)).fetchone()
            q=c.execute("SELECT count(*) FROM silver.quarantine WHERE period=?",(period,)).fetchone()[0]
            gold,gsum=c.execute("SELECT count(*),coalesce(sum(amount_4dp),0) FROM gold.fact_retail_line WHERE period=?",(period,)).fetchone()
            agg_count=c.execute("SELECT coalesce(sum(line_count),0) FROM gold.daily_country WHERE period=?",(period,)).fetchone()[0]
            if bronze!=part["rows"] or bronze!=silver+q or silver!=gold or ssum!=gsum or gold!=agg_count:raise RuntimeError("Batch reconciliation failed")
            c.execute("INSERT INTO ops.loaded_batches VALUES(?,?,?,?,?,?,?,?)",(period,part["sha256"],lake_hash,bronze,silver,q,gold,now()))
            c.execute("UPDATE ops.run_log SET finished_at=?,status='COMMITTED',source_rows=?,inserted_silver=?,inserted_gold=?,quarantine=?,message='Counts and exact 1e-4 GBP sums reconciled' WHERE run_id=?",(now(),bronze,silver,gold,q,run))
            c.execute("COMMIT")
            return {"period":period,"status":"committed","rows":bronze,"silver":silver,"gold":gold,"quarantine":q}
        except Exception:
            c.execute("ROLLBACK");raise
        finally:
            c.execute("DROP VIEW IF EXISTS classified");c.unregister("incoming")
    except Exception as e:
        c.execute("UPDATE ops.run_log SET status='FAILED',finished_at=?,message=? WHERE run_id=?",(now(),str(e)[:250],run));raise
def summaries(c):
    checks=query(c,"""SELECT (SELECT count(*) FROM bronze.transactions) bronze_rows,(SELECT count(*) FROM silver.lines) silver_rows,
      (SELECT count(*) FROM silver.quarantine) quarantine_rows,(SELECT count(*) FROM gold.fact_retail_line) gold_rows,
      (SELECT sum(line_count) FROM gold.daily_country) aggregate_rows,(SELECT count(*) FROM ops.loaded_batches) loaded_periods""")[0]
    kpis=query(c,"""SELECT count(*) line_rows, count(DISTINCT invoice_no) FILTER(WHERE line_kind='sale') sale_invoices,
     count(DISTINCT customer_key) FILTER(WHERE line_kind='sale') known_sale_customers,
     coalesce(sum(gross_4dp),0) gross_4dp,coalesce(sum(cancel_4dp),0) cancel_4dp,coalesce(sum(net_4dp),0) net_4dp,
     coalesce(sum(amount_4dp) FILTER (WHERE line_kind='adjustment'),0) adjustment_4dp,
     count(*) FILTER(WHERE duplicate_candidate) duplicate_candidates,count(*) FILTER(WHERE customer_key IS NULL) missing_customer_lines,
     count(*) FILTER(WHERE line_kind='zero_price') zero_price_lines,count(*) FILTER(WHERE line_kind='adjustment') adjustment_lines,
     min(period) first_period,max(period) last_period FROM gold.fact_retail_line""")[0]
    monthly=query(c,"""SELECT period,sum(gross_4dp) gross_4dp,sum(cancel_4dp) cancel_4dp,sum(net_4dp) net_4dp,
                count(DISTINCT invoice_no) FILTER (WHERE line_kind='sale') sale_invoices FROM gold.fact_retail_line GROUP BY period ORDER BY period""")
    countries=query(c,"SELECT country_key country,sum(gross_4dp) gross_4dp,sum(cancel_4dp) cancel_4dp,sum(net_4dp) net_4dp FROM gold.fact_retail_line GROUP BY country_key ORDER BY gross_4dp DESC LIMIT 12")
    products=query(c,"""SELECT f.product_code,p.product_label,sum(f.gross_4dp) gross_4dp,sum(f.net_4dp) net_4dp 
            FROM gold.fact_retail_line f JOIN gold.dim_product p USING(product_code) GROUP BY f.product_code,p.product_label ORDER BY gross_4dp DESC LIMIT 15""")
    return {"checks":checks,"kpis":kpis,"monthly":monthly,"countries":countries,"products":products,"line_kinds":query(c,"SELECT line_kind,count(*) AS rows,sum(amount_4dp) amount_4dp FROM gold.fact_retail_line GROUP BY line_kind ORDER BY rows DESC"),"batches":query(c,"SELECT * FROM ops.loaded_batches ORDER BY period"),"runs":query(c,"SELECT * FROM ops.run_log ORDER BY started_at DESC LIMIT 30")}
def export(c,artifacts):
    from retail.preview import render
    rid=now().strftime("%Y%m%dT%H%M%S")+"_"+uuid.uuid4().hex[:8];rdir=artifacts/"runs"/rid;rdir.mkdir(parents=True)
    data=summaries(c);ch=data["checks"]
    if ch["bronze_rows"]!=ch["silver_rows"]+ch["quarantine_rows"] or ch["silver_rows"]!=ch["gold_rows"] or ch["gold_rows"]!=ch["aggregate_rows"]:raise ValueError("Full warehouse reconciliation failed")
    # Denormalized portable extract is derived from actual star schema and creates consistent dimensions in Power BI.
    export_sql="""SELECT f.line_id,d.calendar_date AS sale_date,f.invoice_no,f.product_code,p.product_label,f.country_key AS country,
       f.customer_key,f.line_kind,f.quantity,f.amount_4dp,f.gross_4dp,f.cancel_4dp,f.net_4dp,CAST(f.duplicate_candidate AS INTEGER) AS duplicate_candidate
       FROM gold.fact_retail_line f JOIN gold.dim_date d USING(date_key) JOIN gold.dim_product p USING(product_code) ORDER BY line_id"""
    dest=rdir/"retail_for_powerbi.csv"
    c.execute("COPY ("+export_sql+") TO ? (FORMAT CSV,HEADER TRUE)",(str(dest),))
    for name in ("fact_retail_line","dim_date","dim_product","dim_country","dim_customer","dim_line_kind","daily_country"):
        c.execute(f"COPY gold.{name} TO ? (FORMAT PARQUET,COMPRESSION ZSTD)",(str(rdir/(name+".parquet")),))
    # Independently re-read exported fact and reconcile exact amounts.
    with duckdb.connect() as verify:
        v=verify.execute("SELECT count(*),sum(gross_4dp),sum(cancel_4dp),sum(net_4dp) FROM read_parquet(?)",(str(rdir/"fact_retail_line.parquet"),)).fetchone()
    k=data["kpis"];assert v==(ch["gold_rows"],k["gross_4dp"],k["cancel_4dp"],k["net_4dp"])
    data.update(run_id=rid,verified_at_utc=stamp(),source="UCI Online Retail, historical replay; not live retailer access",warehouse="DuckDB SQL",checksums={p.name:sha(p) for p in rdir.iterdir()})
    atomic_text(rdir/"manifest.json",json.dumps(data,indent=2,default=json_default)+"\n")
    # Single portable CSV atomic replacement and manifest pointer. Refresh Power BI only after job completes.
    current=artifacts/"current";current.mkdir(exist_ok=True)
    tmp=current/("retail_for_powerbi."+rid+".tmp");tmp.write_bytes(dest.read_bytes());os.replace(tmp,current/"retail_for_powerbi.csv")
    atomic_text(current/"manifest.json",json.dumps(data,indent=2,default=json_default)+"\n")
    atomic_text(current/"dashboard.html",render(data))
    return data
def run(runtime=RUNTIME,artifacts=ARTIFACTS,source=SOURCE, *,mode="all",period=None,force_export=False):
    manifest=source_manifest(source);runtime.mkdir(parents=True,exist_ok=True);artifacts.mkdir(parents=True,exist_ok=True)
    with lock(runtime),duckdb.connect(str(runtime/"retail.duckdb"),config={"threads":2}) as c:
        c.execute(DDL)
        partitions=manifest["partitions"]
        if mode=="next":
            loaded={r[0] for r in c.execute("SELECT period FROM ops.loaded_batches").fetchall()}
            partitions=[p for p in partitions if p["period"] not in loaded][:1]
        elif period:
            partitions=[p for p in partitions if p["period"]==period]
            if not partitions:raise ValueError("Unknown source period")
        elif mode=="none":partitions=[]
        results=[load(c,runtime,source,p) for p in partitions]
        total=c.execute("SELECT count(*) FROM gold.fact_retail_line").fetchone()[0]
        if total and (force_export or any(x["status"]=="committed" for x in results) or not (artifacts/"current/manifest.json").exists()):
            data=export(c,artifacts);result={"batches":results,"run_id":data["run_id"],"checks":data["checks"],"kpis":data["kpis"]}
        else:result={"batches":results,"status":"no new batch; existing verified export kept"}
        print(json.dumps(result,default=json_default));return result
def cli():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("command",choices=["all","next","period","export","schedule"]);p.add_argument("--period");p.add_argument("--runtime",type=Path,default=RUNTIME);p.add_argument("--artifacts",type=Path,default=ARTIFACTS);p.add_argument("--source",type=Path,default=SOURCE);p.add_argument("--interval",type=float,default=86400);p.add_argument("--max-runs",type=int,default=0);a=p.parse_args()
    if a.command=="period" and not a.period:p.error("--period required")
    if a.command=="schedule":
        if a.interval<1:p.error("Interval must be at least one second")
        i=0
        while not a.max_runs or i<a.max_runs:
            run(a.runtime,a.artifacts,a.source,mode="next");i+=1
            if a.max_runs and i>=a.max_runs:break
            time.sleep(a.interval)
    else:run(a.runtime,a.artifacts,a.source,mode="none" if a.command=="export" else a.command,period=a.period,force_export=a.command=="export")
if __name__=="__main__":cli()
