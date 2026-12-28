"""Validate order-level retail data and produce disclosure-safe aggregates.

Source names, emails, original order/product/customer IDs, city/state and
other unneeded fields are intentionally excluded from exports.
"""
from __future__ import annotations
import argparse
import json
from pathlib import Path
import sqlite3
import pandas as pd

REQUIRED = {
    "Order ID": "order_id",
    "Order Date": "order_date",
    "Ship Date": "ship_date",
    "Customer Segment": "segment",
    "Category": "category",
    "Region": "region",
    "Sales Amount": "recorded_sales",
    "Cost Price": "recorded_cost",
    "Profit": "recorded_profit",
    "Delivery Status": "status",
    "Stock Left": "stock_left",
    "Auto Reorder": "auto_reorder",
    "Reorder Quantity": "reorder_quantity",
}
STATUS = {"Cancelled", "Returned", "Delivered", "Pending"}
NUMERIC = ("recorded_sales", "recorded_cost", "recorded_profit", "stock_left", "reorder_quantity")
DIMENSIONS = ("category", "region", "segment", "order_month", "status")

def clean(raw: pd.DataFrame) -> pd.DataFrame:
    """Validate the supplied one-order-per-row schema. Fail closed on bad data."""
    missing = set(REQUIRED) - set(raw.columns)
    if missing:
        raise ValueError("Missing required columns: " + ", ".join(sorted(missing)))
    if raw.empty:
        raise ValueError("Input has no orders")
    df = raw.loc[:, list(REQUIRED)].rename(columns=REQUIRED).copy()
    if df.isna().any().any():
        raise ValueError("Nulls in required fields: " + ", ".join(df.columns[df.isna().any()]))
    for col in ["order_id", "segment", "category", "region", "status", "auto_reorder"]:
        df[col] = df[col].astype(str).str.strip()
        if df[col].eq("").any():
            raise ValueError(f"Blank values in {col}")
    for col in ("status", "auto_reorder"):
        df[col] = df[col].str.title()
    if df["order_id"].duplicated().any():
        raise ValueError("Order IDs are not unique; expected one row per order. Resolve grain/duplicates before analysis.")
    if not set(df.status).issubset(STATUS):
        raise ValueError("Unknown delivery status; expected Cancelled, Returned, Delivered, Pending")
    if not set(df.auto_reorder).issubset({"Yes","No"}):
        raise ValueError("Auto Reorder must be Yes or No")
    for col in NUMERIC:
        df[col] = pd.to_numeric(df[col], errors="raise")
        if not df[col].map(lambda x: float("-inf") < x < float("inf")).all():
            raise ValueError(f"Non-finite values in {col}")
    if (df[["recorded_sales","recorded_cost","stock_left","reorder_quantity"]] < 0).any().any():
        raise ValueError("Negative recorded sales/cost or inventory quantity")
    for col in ("stock_left","reorder_quantity"):
        if not df[col].mod(1).eq(0).all():
            raise ValueError(f"Fractional quantity in {col}")
        df[col] = df[col].astype(int)
    if ((df.recorded_sales - df.recorded_cost - df.recorded_profit).abs() > 0.011).any():
        raise ValueError("Recorded sales minus cost does not reconcile to recorded profit")
    for col in ("order_date","ship_date"):
        df[col] = pd.to_datetime(df[col], format="%d-%m-%Y", errors="raise")
    if (df.ship_date < df.order_date).any():
        raise ValueError("Ship date precedes order date")
    df["order_to_ship_days"] = (df.ship_date - df.order_date).dt.days
    df["order_month"] = df.order_date.dt.strftime("%Y-%m")
    df["order_date"] = df.order_date.dt.strftime("%Y-%m-%d")
    df["ship_date"] = df.ship_date.dt.strftime("%Y-%m-%d")
    # Drop original order identifiers and replace them with a local sequential key.
    df = df.drop(columns="order_id").reset_index(drop=True)
    df.insert(0, "order_key", range(1, len(df)+1))
    return df

def metrics(df: pd.DataFrame) -> dict:
    sales = float(df.recorded_sales.sum())
    profit = float(df.recorded_profit.sum())
    delivered = df[df.status.eq("Delivered")]
    problematic = int(df.status.isin(["Returned","Cancelled"]).sum())
    return {
        "orders": int(len(df)),
        "recorded_sales": round(sales, 2),
        "recorded_profit": round(profit, 2),
        "recorded_profit_margin_pct": round(100*profit/sales, 2) if sales else None,
        "delivered_orders": int(len(delivered)),
        "delivered_order_pct": round(100*len(delivered)/len(df),2) if len(df) else None,
        "returned_or_cancelled_pct": round(100*problematic/len(df),2) if len(df) else None,
        "delivered_recorded_sales": round(float(delivered.recorded_sales.sum()),2),
        "delivered_recorded_profit": round(float(delivered.recorded_profit.sum()),2),
        "mean_order_to_ship_days": round(float(df.order_to_ship_days.mean()),2) if len(df) else None,
        "stock_zero_rows": int(df.stock_left.eq(0).sum()),
        "auto_reorder_rows": int(df.auto_reorder.eq("Yes").sum())
    }

def summarize(df: pd.DataFrame, *, source: str) -> dict:
    return {
        "source": source,
        "currency": "Unspecified source monetary units",
        "date_min": df.order_date.min(),
        "date_max": df.order_date.max(),
        "metrics": metrics(df),
        # Independent one-dimensional tables; no row-level data or identity fields.
        "breakdowns": {
            dim: [{"label":str(label), **metrics(group)} for label, group in df.groupby(dim, sort=True)]
            for dim in DIMENSIONS
        }
    }

def read_csv(path: Path) -> pd.DataFrame:
    return pd.read_csv(path, dtype={"Order ID":"string"})

def export(df: pd.DataFrame, out: Path, *, source: str) -> dict:
    out.mkdir(parents=True, exist_ok=True)
    report = summarize(df, source=source)
    (out/"report.json").write_text(json.dumps(report,indent=2,allow_nan=False)+"\n",encoding="utf-8")
    df.to_csv(out/"orders_for_powerbi.csv",index=False)
    for dim, rows in report["breakdowns"].items():
        pd.DataFrame(rows).to_csv(out/f"by_{dim}.csv",index=False)
    with sqlite3.connect(out/"analytics.sqlite") as conn:
        df.to_sql("fact_orders",conn,index=False,if_exists="replace")
    return report

def main() -> None:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--input",type=Path,required=True)
    p.add_argument("--out",type=Path,default=Path("artifacts/local"))
    p.add_argument("--source",default="User-provided retail order extract (provenance pending)")
    args=p.parse_args()
    if args.input.resolve() == (args.out/"orders_for_powerbi.csv").resolve():
        p.error("Input and generated file must differ")
    report=export(clean(read_csv(args.input)),args.out,source=args.source)
    print(json.dumps(report["metrics"],indent=2,allow_nan=False))

if __name__ == "__main__":
    main()
