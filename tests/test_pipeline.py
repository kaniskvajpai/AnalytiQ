import json
import sqlite3
import tempfile
import unittest
from pathlib import Path
from analytiq.make_fixture import fixture
from analytiq.pipeline import clean, read_csv, summarize, export

class PipelineTest(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.path=Path(self.tmp.name)/"source.csv"
        fixture(self.path)
        self.raw=read_csv(self.path)
    def test_metrics_and_privacy(self):
        self.raw["Customer Name"]="Private Example"
        self.raw["Supplier Email"]="private@example.invalid"
        df=clean(self.raw)
        self.assertNotIn("Customer Name",df)
        self.assertNotIn("Supplier Email",df)
        self.assertNotIn("order_id",df)
        r=summarize(df,source="Synthetic test fixture")
        m=r["metrics"]
        self.assertEqual(m["orders"],5)
        self.assertEqual(m["recorded_sales"],500)
        self.assertEqual(m["recorded_profit"],75)
        self.assertEqual(m["recorded_profit_margin_pct"],15)
        self.assertEqual(m["delivered_order_pct"],40)
        self.assertEqual(m["returned_or_cancelled_pct"],40)
        self.assertEqual(m["delivered_recorded_sales"],100)
        self.assertEqual(m["mean_order_to_ship_days"],2.8)
        for breakdown in r["breakdowns"].values():
            self.assertEqual(sum(x["orders"] for x in breakdown),5)
    def test_invalid_data(self):
        for col,value in [("Order ID","FIX002"),("Ship Date","31-12-2024"),("Profit",1000),("Delivery Status","Unknown"),("Stock Left",float("inf"))]:
            invalid=self.raw.copy()
            invalid[col]=invalid[col].astype(object)
            invalid.loc[0,col]=value
            with self.subTest(col=col), self.assertRaises(ValueError):
                clean(invalid)
    def test_export_sql_reconciliation(self):
        out=Path(self.tmp.name)/"out"
        report=export(clean(self.raw),out,source="Synthetic test fixture")
        with sqlite3.connect(out/"analytics.sqlite") as con:
            count,sales,profit=con.execute("SELECT COUNT(*),SUM(recorded_sales),SUM(recorded_profit) FROM fact_orders").fetchone()
        self.assertEqual((count,sales,profit),(5,500,75))
        self.assertEqual(json.loads((out/"report.json").read_text()),report)
        self.assertTrue((out/"orders_for_powerbi.csv").exists())
    def test_missing_columns(self):
        with self.assertRaises(ValueError):
            clean(self.raw.drop(columns=["Region"]))
    def test_zero_sales_group_margin(self):
        df=clean(self.raw.iloc[[4]])
        self.assertIsNone(summarize(df,source="Synthetic test fixture")["metrics"]["recorded_profit_margin_pct"])

if __name__=="__main__":
    unittest.main()
