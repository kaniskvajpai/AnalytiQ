"""Optional actual local PySpark transformation and parity benchmark (no Databricks account)."""
from pathlib import Path
import argparse,json,os
from pyspark.sql import SparkSession,functions as F,Window
ROOT=Path(__file__).resolve().parents[1]
def main():
 p=argparse.ArgumentParser();p.add_argument("--source",type=Path,default=ROOT/"data/source");p.add_argument("--expected",type=Path,default=ROOT/"artifacts/current/manifest.json");p.add_argument("--out",type=Path,default=ROOT/"docs/spark_validation.json");a=p.parse_args()
 os.environ.setdefault("SPARK_LOCAL_IP","127.0.0.1")
 spark=(SparkSession.builder.master("local[2]").appName("AnalytiQ-Retail-independent-check").config("spark.ui.enabled","false").config("spark.sql.shuffle.partitions","8").config("spark.driver.bindAddress","127.0.0.1").getOrCreate())
 try:
    df=spark.read.parquet(str(a.source.resolve()/"*.parquet"))
    required=(F.col("invoice_no").isNotNull() & (F.trim("invoice_no")!="") & F.col("stock_code").isNotNull() & (F.trim("stock_code")!="") & F.col("invoice_ts").isNotNull() & F.col("country").isNotNull() & (F.trim("country")!="") & F.col("quantity").isNotNull() & (F.col("quantity")!=0) & F.col("unit_price_4dp").isNotNull())
    ok=df.filter(required)
    w=Window.partitionBy("invoice_no","stock_code","description","quantity","invoice_ts","unit_price_4dp","customer_token","country").orderBy("source_row")
    c=F.upper(F.substring("invoice_no",1,1))=="C"
    typed=ok.withColumn("line_kind",F.when(F.col("unit_price_4dp")==0,"zero_price")
      .when((F.col("quantity")>0)&(F.col("unit_price_4dp")>0)&~c,"sale")
      .when((F.col("quantity")<0)&(F.col("unit_price_4dp")>0)&c,"cancellation").otherwise("adjustment"))\
      .withColumn("amount_4dp",F.col("quantity")*F.col("unit_price_4dp"))\
      .withColumn("duplicate_candidate",F.row_number().over(w)>1)
    sale=F.col("line_kind")=="sale";cancel=F.col("line_kind")=="cancellation";adjust=F.col("line_kind")=="adjustment"
    totals=typed.agg(F.count("*").alias("line_rows"),F.countDistinct(F.when(sale,F.col("invoice_no"))).alias("sale_invoices"),
      F.countDistinct(F.when(sale,F.col("customer_token"))).alias("known_sale_customers"),
      F.sum(F.when(sale,F.col("amount_4dp")).otherwise(0)).alias("gross_4dp"),
      F.sum(F.when(cancel,-F.col("amount_4dp")).otherwise(0)).alias("cancel_4dp"),
      F.sum(F.when(sale|cancel,F.col("amount_4dp")).otherwise(0)).alias("net_4dp"),
      F.sum(F.when(adjust,F.col("amount_4dp")).otherwise(0)).alias("adjustment_4dp"),
      F.sum(F.when(F.col("duplicate_candidate"),1).otherwise(0)).alias("duplicate_candidates"),
      F.sum(F.when(F.col("customer_token").isNull(),1).otherwise(0)).alias("missing_customer_lines"),
      F.sum(F.when(F.col("line_kind")=="zero_price",1).otherwise(0)).alias("zero_price_lines"),
      F.sum(F.when(adjust,1).otherwise(0)).alias("adjustment_lines")).first().asDict()
    source_rows=df.count()
    expected=json.loads(a.expected.read_text());match={x:totals[x]==expected["kpis"][x] for x in totals}
    match["source_rows"]=source_rows==expected["checks"]["bronze_rows"]
    result={"engine":"Apache Spark local[2] (PySpark), not Databricks","spark_version":spark.version,"source_rows":source_rows,"totals":totals,"checks":match,"all_match":all(match.values())}
    a.out.write_text(json.dumps(result,indent=2)+"\n")
    print(json.dumps(result));assert result["all_match"]
 finally:spark.stop()
if __name__=="__main__":main()
