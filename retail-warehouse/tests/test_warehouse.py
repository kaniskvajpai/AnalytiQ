import json,tempfile,unittest,datetime as dt
from pathlib import Path
import pyarrow as pa,pyarrow.parquet as pq,duckdb
from retail.prepare import SCHEMA,sha
from retail.pipeline import DDL,load,run,summaries
def row(i,period,**kw):
    d=dict(source_row=i,period=period,invoice_no="I"+str(i),stock_code="A",description="Lamp",quantity=2,invoice_ts=dt.datetime.fromisoformat(period+"-02T10:00:00"),unit_price_4dp=15000,customer_token="C1",country="UK");d.update(kw);return d
class PipelineTests(unittest.TestCase):
 def setUp(self):
    self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup);self.root=Path(self.tmp.name);self.source=self.root/"source";self.source.mkdir();self.runtime=self.root/"runtime";self.runtime.mkdir();self.artifacts=self.root/"artifacts"
    x=row(2,"2010-12")
    self.parts=[]
    fixture={"2010-12":[x,{**x,"source_row":3},row(4,"2010-12",invoice_no="C4",quantity=-1),row(5,"2010-12",customer_token=None,unit_price_4dp=0),row(6,"2010-12",stock_code=None)],
             "2011-01":[row(7,"2011-01",invoice_no="J",stock_code="B",description=None,quantity=3),row(8,"2011-01",stock_code="B",description="New label",unit_price_4dp=-10)]}
    for period,rows in fixture.items():
        path=self.source/(period+".parquet");pq.write_table(pa.Table.from_pylist(rows,schema=SCHEMA),path);self.parts.append({"period":period,"file":path.name,"rows":len(rows),"sha256":sha(path)})
    (self.source/"manifest.json").write_text(json.dumps({"rows":7,"partitions":self.parts}))
 def connect(self):
    c=duckdb.connect(str(self.runtime/"w.duckdb"));c.execute(DDL);return c
 def test_incremental_dedup_quarantine_and_exact_value(self):
    with self.connect() as c:
        load(c,self.runtime,self.source,self.parts[0]);load(c,self.runtime,self.source,self.parts[0]);d=summaries(c);k=d["kpis"]
        self.assertEqual(d["checks"]["bronze_rows"],5);self.assertEqual(d["checks"]["quarantine_rows"],1)
        self.assertEqual(d["checks"]["gold_rows"],4);self.assertEqual(k["duplicate_candidates"],1)
        self.assertEqual(k["gross_4dp"],60000);self.assertEqual(k["cancel_4dp"],15000);self.assertEqual(k["net_4dp"],45000)
        self.assertEqual(k["sale_invoices"],1);self.assertEqual(k["missing_customer_lines"],1)
        self.assertEqual(c.execute("select count(*) from ops.loaded_batches").fetchone()[0],1)
        self.assertTrue((self.runtime/"lake/bronze/2010-12.parquet").exists())
 def test_failed_batch_rollback_and_retry(self):
    with self.connect() as c:
        load(c,self.runtime,self.source,self.parts[0])
        with self.assertRaises(RuntimeError):load(c,self.runtime,self.source,self.parts[1],fail_after_silver=True)
        self.assertEqual(c.execute("select count(*) from bronze.transactions").fetchone()[0],5)
        self.assertEqual(c.execute("select count(*) from ops.run_log where status='FAILED'").fetchone()[0],1)
        load(c,self.runtime,self.source,self.parts[1])
        self.assertEqual(c.execute("select count(*) from gold.fact_retail_line").fetchone()[0],6)
        self.assertEqual(c.execute("select product_label from gold.dim_product where product_code='B'").fetchone()[0],"New label")
 def test_changed_source_rejected_and_previous_state_untouched(self):
    with self.connect() as c:
        load(c,self.runtime,self.source,self.parts[0]);path=self.source/self.parts[1]["file"];path.write_bytes(b"tamper")
        with self.assertRaises(ValueError):load(c,self.runtime,self.source,self.parts[1])
        self.assertEqual(c.execute("select count(*) from bronze.transactions").fetchone()[0],5)
 def test_immutable_lake_tamper_detected(self):
    with self.connect() as c:
        with self.assertRaises(RuntimeError):load(c,self.runtime,self.source,self.parts[0],fail_after_silver=True)
        path=self.runtime/"lake/bronze/2010-12.parquet";pq.write_table(pa.Table.from_pylist([row(100,"2010-12")],schema=SCHEMA),path)
        with self.assertRaises(ValueError):load(c,self.runtime,self.source,self.parts[0])
        self.assertEqual(c.execute("select count(*) from bronze.transactions").fetchone()[0],0)
 def test_next_and_noop_export_preserved(self):
    a=run(self.runtime,self.artifacts,self.source,mode="next")
    b=run(self.runtime,self.artifacts,self.source,mode="next")
    manifest=self.artifacts/"current/manifest.json";old=manifest.read_bytes()
    c=run(self.runtime,self.artifacts,self.source,mode="next")
    self.assertEqual(a["checks"]["loaded_periods"],1);self.assertEqual(b["checks"]["loaded_periods"],2)
    self.assertEqual(manifest.read_bytes(),old);self.assertEqual(c["batches"],[])
if __name__=="__main__":unittest.main()
