import tempfile,unittest
from pathlib import Path
import pandas as pd
from analytiq.generate_demo import generate
from analytiq.pipeline import clean

class GeneratorTest(unittest.TestCase):
    def test_seed_count_discount_reorder(self):
        with tempfile.TemporaryDirectory() as tmp:
            a=Path(tmp)/"a.csv";b=Path(tmp)/"b.csv"
            generate(a,1000,42);generate(b,1000,42)
            self.assertEqual(a.read_bytes(),b.read_bytes())
            raw=pd.read_csv(a)
            self.assertEqual(len(clean(raw)),1000)
            self.assertTrue(raw["Stock Left"].lt(10).any())
            self.assertTrue(raw["Auto Reorder"].eq("Yes").eq(raw["Stock Left"].lt(10)).all())
            calc=(raw["Quantity"]*raw["Unit Price"]*(1-raw["Discount"])).round(2)
            self.assertTrue(calc.eq(raw["Sales Amount"]).all())
    def test_overwrite_prevented(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)/"a.csv";generate(p,5,42)
            with self.assertRaises(FileExistsError):generate(p,5,42)
if __name__=="__main__":unittest.main()
