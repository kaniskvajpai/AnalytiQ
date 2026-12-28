"""Create a small, explicitly synthetic software-test input. Not evidence of actual retail operations."""
from pathlib import Path
import argparse
import csv

def fixture(path: Path) -> None:
    path.parent.mkdir(parents=True,exist_ok=True)
    if path.exists():
        raise FileExistsError(f"Refusing to replace {path}")
    fields=["Order ID","Order Date","Ship Date","Customer Segment","Category","Region","Sales Amount","Cost Price","Profit","Delivery Status","Stock Left","Auto Reorder","Reorder Quantity"]
    rows=[
        ["FIX001","01-01-2025","03-01-2025","Consumer","Grocery","North",100,70,30,"Delivered",0,"Yes",5],
        ["FIX002","02-01-2025","06-01-2025","Corporate","Furniture","South",200,170,30,"Returned",8,"No",0],
        ["FIX003","01-02-2025","02-02-2025","Home Office","Electronics","North",80,95,-15,"Cancelled",4,"No",0],
        ["FIX004","02-02-2025","07-02-2025","Consumer","Grocery","South",120,90,30,"Pending",1,"Yes",7],
        ["FIX005","03-02-2025","05-02-2025","Corporate","Furniture","South",0,0,0,"Delivered",10,"No",0],
    ]
    with path.open("w",newline="",encoding="utf-8") as f:
        writer=csv.writer(f); writer.writerow(fields);writer.writerows(rows)

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--output",type=Path,default=Path("data/synthetic_test_fixture.csv"))
    fixture(p.parse_args().output)
