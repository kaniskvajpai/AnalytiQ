"""Reproducibly convert public UCI workbook into traceable, minimized month partitions."""
import argparse,hashlib,json,math,zipfile
from pathlib import Path
from decimal import Decimal
from datetime import datetime
import openpyxl,pyarrow as pa,pyarrow.parquet as pq

ROOT=Path(__file__).resolve().parents[1]
SOURCE=ROOT/"data/source"; ARCHIVE=ROOT/"input/uci/online_retail.zip"
ARCHIVE_HASH="f5385cbb54bbebf7196389109c6b0621faab0c304e3702548165e71c84aede8b"
HEADERS=["InvoiceNo","StockCode","Description","Quantity","InvoiceDate","UnitPrice","CustomerID","Country"]
SCHEMA=pa.schema([("source_row",pa.int64()),("period",pa.string()),("invoice_no",pa.string()),("stock_code",pa.string()),("description",pa.string()),("quantity",pa.int64()),("invoice_ts",pa.timestamp("us")),("unit_price_4dp",pa.int64()),("customer_token",pa.string()),("country",pa.string())])
def sha(p):
    h=hashlib.sha256()
    with Path(p).open("rb") as f:
        for chunk in iter(lambda:f.read(1024*1024),b""):h.update(chunk)
    return h.hexdigest()
def strval(v):
    if v is None:return None
    if isinstance(v,float) and v.is_integer():return str(int(v))
    return str(v)
def prepare(archive:Path,out:Path):
    if sha(archive)!=ARCHIVE_HASH:raise ValueError("Source archive checksum differs from pinned UCI edition")
    out.mkdir(parents=True,exist_ok=True)
    if (out/"manifest.json").exists():raise FileExistsError("Use a new empty source output rather than replacing immutable partitions")
    with zipfile.ZipFile(archive) as z,z.open("Online Retail.xlsx") as f:
        wb=openpyxl.load_workbook(f,read_only=True,data_only=True)
        ws=wb.active;rows=ws.iter_rows(values_only=True)
        assert list(next(rows))==HEADERS
        bucket={};counts={};writers={};parts=[];count=0
        try:
            for i,(invoice,stock,description,qty,dt,price,customer,country) in enumerate(rows,2):
                count+=1
                if dt is None or not isinstance(dt,datetime):period="undated";dt=None
                else:period=dt.strftime("%Y-%m")
                scaled=None
                if price is not None:
                    d=Decimal(str(price))*10000
                    if d!=d.to_integral_value():raise ValueError(f"Unrepresentable source price at row {i}")
                    scaled=int(d)
                cust=strval(customer)
                token=hashlib.sha256(("uci-online-retail-customer:"+cust).encode()).hexdigest()[:20] if cust is not None else None
                record=dict(source_row=i,period=period,invoice_no=strval(invoice),stock_code=strval(stock),description=strval(description),quantity=int(qty) if qty is not None and int(qty)==qty else None,invoice_ts=dt,unit_price_4dp=scaled,customer_token=token,country=strval(country))
                bucket.setdefault(period,[]).append(record);counts[period]=counts.get(period,0)+1
                if len(bucket[period])>=12000:
                    if period not in writers:writers[period]=pq.ParquetWriter(out/f"{period}.parquet",SCHEMA,compression="zstd")
                    writers[period].write_table(pa.Table.from_pylist(bucket[period],schema=SCHEMA));bucket[period].clear()
            for period,b in bucket.items():
                if period not in writers:writers[period]=pq.ParquetWriter(out/f"{period}.parquet",SCHEMA,compression="zstd")
                if b:writers[period].write_table(pa.Table.from_pylist(b,schema=SCHEMA))
        finally:
            for w in writers.values():w.close()
            wb.close()
    if count!=541909:raise ValueError(f"Unexpected row count {count}")
    for period,n in sorted(counts.items()):
        p=out/f"{period}.parquet";parts.append(dict(period=period,file=p.name,rows=n,sha256=sha(p)))
    manifest={"dataset":"Online Retail (UCI 352)","citation":"Chen, D. (2015). Online Retail [Dataset]. UCI Machine Learning Repository. https://doi.org/10.24432/C5BW33","source_url":"https://archive.ics.uci.edu/dataset/352/online-retail","archive_url":"https://archive.ics.uci.edu/static/public/352/online+retail.zip","license":"CC BY 4.0","archive_sha256":ARCHIVE_HASH,"rows":count,"source_grain":"original workbook row; source_row is original Excel row number, not a transaction ID","modifications":"Month partitions, exact 1/10000 GBP units, pseudonymous customer token, source row ordinal. Raw customer number omitted; token is deterministic, not a guarantee of anonymity.","partitions":parts}
    (out/"manifest.json").write_text(json.dumps(manifest,indent=2)+"\n")
    print(json.dumps(manifest,indent=2))
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--archive",type=Path,default=ARCHIVE);p.add_argument("--out",type=Path,default=SOURCE);a=p.parse_args();prepare(a.archive,a.out)
