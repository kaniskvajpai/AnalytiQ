"""Optional explicit free-trial-only upload into an isolated Snowflake run schema.
Verified on the project owner's authorized student trial. No credentials in files.
"""
import argparse,json,re,hashlib,getpass
from pathlib import Path
import pyarrow.parquet as pq
from retail.prepare import sha
ROOT=Path(__file__).resolve().parents[1]
TABLES={
 "fact_retail_line":"LINE_ID NUMBER(19,0), DATE_KEY NUMBER(10,0), PERIOD VARCHAR, INVOICE_NO VARCHAR, PRODUCT_CODE VARCHAR, COUNTRY_KEY VARCHAR, CUSTOMER_KEY VARCHAR, LINE_KIND VARCHAR, QUANTITY NUMBER(19,0), AMOUNT_4DP NUMBER(19,0), GROSS_4DP NUMBER(19,0), CANCEL_4DP NUMBER(19,0), NET_4DP NUMBER(19,0), DUPLICATE_CANDIDATE BOOLEAN",
 "dim_date":"DATE_KEY NUMBER(10,0), CALENDAR_DATE DATE, YEAR NUMBER(10,0), MONTH_NO NUMBER(10,0), YEAR_MONTH VARCHAR",
 "dim_product":"PRODUCT_CODE VARCHAR, PRODUCT_LABEL VARCHAR",
 "dim_country":"COUNTRY_KEY VARCHAR, COUNTRY_NAME VARCHAR",
 "dim_customer":"CUSTOMER_KEY VARCHAR",
 "dim_line_kind":"LINE_KIND VARCHAR, EXPLANATION VARCHAR",
}
def main():
 p=argparse.ArgumentParser(description=__doc__);p.add_argument("--account",required=True);p.add_argument("--user",required=True);p.add_argument("--warehouse",required=True);p.add_argument("--role");p.add_argument("--authenticator",choices=["snowflake","externalbrowser"],default="snowflake");p.add_argument("--totp",action="store_true",help="Prompt locally for an authenticator app code if required");p.add_argument("--confirm-unbilled-trial",action="store_true");p.add_argument("--artifacts",type=Path,default=ROOT/"artifacts");a=p.parse_args()
 if not a.confirm_unbilled_trial:p.error("Confirm a no-card unpaid Snowflake trial and use only its free credits before uploading.")
 for value in (a.warehouse,a.role):
    if value and not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]{0,80}",value):p.error("Invalid local lab identifier")
 manifest=json.loads((a.artifacts/"current/manifest.json").read_text())
 rid=manifest["run_id"];assert re.fullmatch(r"[0-9]{8}T[0-9]{6}_[0-9a-f]{8}",rid)
 root=a.artifacts/"runs"/rid
 for table in TABLES:
    filename=table+".parquet";assert sha(root/filename)==manifest["checksums"][filename],filename
 import snowflake.connector
 from snowflake.connector.pandas_tools import write_pandas
 database="ANALYTIQ_RETAIL_LAB";schema=("RUN_"+rid).upper()
 options={"account":a.account,"user":a.user,"authenticator":a.authenticator,"warehouse":a.warehouse.upper(),"client_store_temporary_credential":False}
 if a.authenticator=="snowflake":
    options["password"]=getpass.getpass("Snowflake password (hidden): ")
    if a.totp:options["passcode"]=getpass.getpass("Authenticator app code (hidden): ")
 elif a.totp:p.error("--totp is only for native Snowflake authentication.")
 if a.role:options["role"]=a.role.upper()
 with snowflake.connector.connect(**options) as conn:
    with conn.cursor() as cur:
        cur.execute("CREATE DATABASE IF NOT EXISTS "+database)
        # Isolated new schema; fail if it exists rather than overwriting.
        cur.execute(f"CREATE SCHEMA {database}.{schema}")
        for table,ddl in TABLES.items():
            name=table.upper();cur.execute(f"CREATE TABLE {database}.{schema}.{name} ({ddl})")
            frame=pq.read_table(root/(table+".parquet")).to_pandas();frame.columns=[x.upper() for x in frame.columns]
            success,chunks,rows,_=write_pandas(conn,frame,name,database=database,schema=schema,auto_create_table=False,quote_identifiers=True)
            if not success or rows!=len(frame):raise RuntimeError("Upload counts did not match; isolated schema left for inspection")
        count=cur.execute(f"SELECT COUNT(*),SUM(GROSS_4DP),SUM(CANCEL_4DP),SUM(NET_4DP) FROM {database}.{schema}.FACT_RETAIL_LINE").fetchone()
        k=manifest["kpis"]
        if tuple(int(x) for x in count)!=(manifest["checks"]["gold_rows"],k["gross_4dp"],k["cancel_4dp"],k["net_4dp"]):raise RuntimeError("Cloud reconciliation failed")
        cur.execute(f"""CREATE VIEW {database}.{schema}.BI_RETAIL AS SELECT f.line_id,d.calendar_date AS sale_date,f.invoice_no,f.product_code,p.product_label,f.country_key AS country,f.customer_key,f.line_kind,f.quantity,f.amount_4dp,f.gross_4dp,f.cancel_4dp,f.net_4dp,IFF(f.duplicate_candidate,1,0) AS duplicate_candidate FROM {database}.{schema}.FACT_RETAIL_LINE f JOIN {database}.{schema}.DIM_DATE d USING(date_key) JOIN {database}.{schema}.DIM_PRODUCT p USING(product_code)""")
        view=cur.execute(f"SELECT COUNT(*),SUM(GROSS_4DP),SUM(CANCEL_4DP),SUM(NET_4DP) FROM {database}.{schema}.BI_RETAIL").fetchone()
        if tuple(int(x) for x in view)!=tuple(int(x) for x in count):raise RuntimeError("BI view reconciliation failed")
        print(json.dumps({"status":"reconciled","database":database,"schema":schema,"run_id":rid,"rows":int(count[0]),"gross_4dp":int(count[1]),"cancel_4dp":int(count[2]),"net_4dp":int(count[3])}))
if __name__=="__main__":main()
