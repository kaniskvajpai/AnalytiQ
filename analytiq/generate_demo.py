"""Generate deterministic retail orders with no names, emails or personal data.

This corrects the original generator's indentation and discount-unit handling.
The data are illustrative, not real business performance or a replica of the
archived 878-order source.
"""
from datetime import date,timedelta
from pathlib import Path
import argparse,csv,random

def generate(path:Path,rows:int=1000,seed:int=42):
    if rows<1:
        raise ValueError("rows must be positive")
    if path.exists():
        raise FileExistsError(f"Refusing to replace {path}")
    path.parent.mkdir(parents=True,exist_ok=True)
    rng=random.Random(seed)
    fields=["Order ID","Order Date","Ship Date","Customer Segment","Category","Region","Quantity","Unit Price","Discount","Sales Amount","Cost Price","Profit","Delivery Status","Stock Left","Auto Reorder","Reorder Quantity","Payment Mode"]
    with path.open("w",newline="",encoding="utf-8") as f:
        w=csv.DictWriter(f,fieldnames=fields);w.writeheader()
        for i in range(rows):
            dt=date(2025,1,1)+timedelta(days=rng.randrange(365)); ship=dt+timedelta(days=rng.randint(1,10))
            quantity=rng.randint(1,10);price=rng.randint(100,5000);discount=rng.choice([0,.1,.2,.3])
            sales=round(quantity*price*(1-discount),2)
            cost=round(sales*rng.uniform(.6,.9),2)
            stock=rng.randint(0,100);reorder=stock<10
            w.writerow({"Order ID":f"DEMO{i+1:05d}","Order Date":dt.strftime("%d-%m-%Y"),"Ship Date":ship.strftime("%d-%m-%Y"),
              "Customer Segment":rng.choice(["Consumer","Corporate","Home Office","Small Business"]),
              "Category":rng.choice(["Furniture","Office Supplies","Electronics","Grocery"]),"Region":rng.choice(["North","South","East","West"]),
              "Quantity":quantity,"Unit Price":price,"Discount":discount,"Sales Amount":sales,"Cost Price":cost,"Profit":round(sales-cost,2),
              "Delivery Status":rng.choices(["Delivered","Pending","Cancelled","Returned"],weights=[70,15,8,7])[0],
              "Stock Left":stock,"Auto Reorder":"Yes" if reorder else "No","Reorder Quantity":rng.randint(20,50) if reorder else 0,
              "Payment Mode":rng.choice(["Credit Card","PayPal","Bank Transfer","Cash"])})
if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--output",type=Path,default=Path("data/generated_superstore.csv"))
    p.add_argument("--rows",type=int,default=1000);p.add_argument("--seed",type=int,default=42)
    a=p.parse_args();generate(a.output,a.rows,a.seed)
