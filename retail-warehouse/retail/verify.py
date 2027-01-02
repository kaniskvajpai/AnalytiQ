"""Independent source/warehouse reconciliation and PBIP metadata/CSV parity (BIM or TMDL)."""
from pathlib import Path
from collections import defaultdict
import json,csv,io,base64,gzip,re,hashlib,sqlite3
import pyarrow.parquet as pq,duckdb
from retail.prepare import sha,SOURCE
ROOT=Path(__file__).resolve().parents[1]
def calculate(rows):
    result={k:0 for k in ("line_rows","gross_4dp","cancel_4dp","net_4dp","adjustment_4dp","duplicate_candidates","missing_customer_lines","zero_price_lines","adjustment_lines","quarantine_rows")}
    invoices=set();customers=set();seen=set()
    for x in rows:
        invoice,code,description,qty,ts,price,cust,country=(x[k] for k in ("invoice_no","stock_code","description","quantity","invoice_ts","unit_price_4dp","customer_token","country"))
        if not invoice or not invoice.strip() or not code or not code.strip() or ts is None or not country or not country.strip() or qty is None or qty==0 or price is None:
            result["quarantine_rows"]+=1;continue
        fingerprint=(invoice,code,description,qty,ts,price,cust,country)
        result["duplicate_candidates"]+=fingerprint in seen;seen.add(fingerprint)
        result["line_rows"]+=1;result["missing_customer_lines"]+=cust is None
        amt=qty*price
        if price==0:result["zero_price_lines"]+=1
        elif qty>0 and price>0 and not invoice.upper().startswith("C"):
            result["gross_4dp"]+=amt;result["net_4dp"]+=amt;invoices.add(invoice)
            if cust is not None:customers.add(cust)
        elif qty<0 and price>0 and invoice.upper().startswith("C"):
            result["cancel_4dp"]-=amt;result["net_4dp"]+=amt
        else:result["adjustment_4dp"]+=amt;result["adjustment_lines"]+=1
    result.update(sale_invoices=len(invoices),known_sale_customers=len(customers))
    return result
def read_model_metadata(modeldir):
    """Read legacy BIM or the TMDL definition produced by Desktop Save."""
    definition=modeldir/"definition"
    if (definition/"model.tmdl").is_file():
        entities={}
        table_sources={}
        # TMDL names with spaces are enclosed in single quotes; doubled quotes escape a quote.
        token=r"'(?:[^']|'')+'|[^\s=]+"
        def unquote(name):
            return name[1:-1].replace("''","'") if name.startswith("'") else name
        for f in sorted((definition/"tables").glob("*.tmdl")):
            t=f.read_text(encoding="utf-8-sig")
            table=re.search(r"(?m)^table\s+("+token+r")(?=\s|$)",t)
            if table is None:raise ValueError(f"Cannot read TMDL table declaration: {f.name}")
            name=unquote(table.group(1))
            entities[name]={unquote(k):kind.title() for kind,k in re.findall(r"(?m)^\s+(column|measure)\s+("+token+r")(?=\s|=|$)",t)}
            table_sources[name]=t
        if "FactRetail" not in entities:raise ValueError("Missing FactRetail table in TMDL model")
        expressions="\n".join(p.read_text(encoding="utf-8-sig") for p in definition.rglob("*.tmdl") if p.parent.name!="tables")
        param=re.search(r'(?m)^\s*expression\s+DataFilePath\s*=\s*(?:`{3}\s*)?("(?:""|[^"\r\n])*")',expressions)
        raw=param.group(1) if param else None
        reltext=(definition/"relationships.tmdl").read_text(encoding="utf-8-sig")
        pairs=set()
        for block in re.split(r"(?m)^relationship\s+[^\r\n]+",reltext)[1:]:
            f=re.search(r"(?m)^\s+fromColumn:\s*(.+?)\s*$",block)
            t=re.search(r"(?m)^\s+toColumn:\s*(.+?)\s*$",block)
            if f and t:pairs.add((f.group(1).replace("'",""),t.group(1).replace("'","")))
        return entities,table_sources["FactRetail"],raw,pairs,"TMDL"
    legacy=modeldir/"model.bim"
    if not legacy.is_file():raise FileNotFoundError(f"No model.bim or definition/model.tmdl under {modeldir}")
    model=json.loads(legacy.read_text(encoding="utf-8-sig"))["model"]
    fact=next(t for t in model["tables"] if t["name"]=="FactRetail")
    expr=fact["partitions"][0]["source"]["expression"]
    expr="\n".join(expr) if isinstance(expr,list) else expr
    entities={t["name"]:{**{x["name"]:"Column" for x in t["columns"]},**{x["name"]:"Measure" for x in t.get("measures",[])}} for t in model["tables"]}
    raw=next((e["expression"] for e in model.get("expressions",[]) if e["name"]=="DataFilePath"),None)
    if isinstance(raw,list):raw="\n".join(raw)
    pairs={(r["fromTable"]+"."+r["fromColumn"],r["toTable"]+"."+r["toColumn"]) for r in model["relationships"]}
    return entities,expr,raw,pairs,"BIM"

def check_powerbi(root,source_rows,checks):
    entities,expr,raw,rels,fmt=read_model_metadata(root/"powerbi_retail/AnalytIQ.SemanticModel")
    match=re.match(r'\s*"((?:""|[^"\r\n])*)"',raw or "")
    path=match.group(1).replace('""','"') if match else ""
    expected=root/"artifacts/current/retail_for_powerbi.csv"
    if path:
        csv_path=Path(path)
        if not csv_path.is_absolute():csv_path=root/csv_path
        if not csv_path.is_file():raise FileNotFoundError(f"Power BI DataFilePath does not exist: {csv_path}")
        checks["powerbi_full_csv_sha256"]=sha(csv_path)==sha(expected)
        with csv_path.open(encoding="utf-8-sig",newline="") as f:
            checks["powerbi_line_count"]=sum(1 for _ in csv.DictReader(f))==source_rows
        mode="external CSV"
    else:
        payload=re.search(r'Text.Combine\(\{(.*?)\}\)',expr,re.S)
        if not payload:raise ValueError("No usable DataFilePath or embedded fixture; choose the verified CSV in Power BI")
        data=gzip.decompress(base64.b64decode("".join(re.findall(r'"([A-Za-z0-9+/=]+)"',payload.group(1)))))
        checks["powerbi_full_csv_sha256"]=hashlib.sha256(data).hexdigest()==sha(expected)
        checks["powerbi_line_count"]=sum(1 for _ in csv.DictReader(io.StringIO(data.decode("utf-8-sig"))))==source_rows
        mode="embedded CSV"
    visuals=list((root/"powerbi_retail/AnalytIQ.Report/definition/pages").glob("*/visuals/*/visual.json"))
    refs=[]
    def collect(value):
        if isinstance(value,dict):
            for kind,x in value.items():
                if kind in ("Column","Measure") and isinstance(x,dict) and "Property" in x:
                    entity=x.get("Expression",{}).get("SourceRef",{}).get("Entity")
                    if entity:refs.append((entity,x["Property"],kind))
                else:collect(x)
        elif isinstance(value,list):
            for x in value:collect(x)
    for p in visuals:
        visual=json.loads(p.read_text(encoding="utf-8-sig"))
        collect(visual.get("visual",{}).get("query",{}).get("queryState",{}))
    checks["visual_field_bindings"]=bool(visuals and refs) and all(entities.get(e,{}).get(k)==kind for e,k,kind in refs)
    expected_rels={("FactRetail.sale_date","Date.Date"),("FactRetail.country","Country.country"),("FactRetail.line_kind","LineKind.line_kind"),("FactRetail.customer_key","Customer.customer_key")}
    product_col="product_key" if "product_key" in entities["FactRetail"] else "product_code"
    expected_rels.add(("FactRetail."+product_col,"Product."+product_col))
    checks["five_dim_relationships"]=expected_rels<=rels
    return len(visuals),fmt,mode,path

def main():
    source=json.loads((SOURCE/"manifest.json").read_text(encoding="utf-8-sig"))
    manifest=json.loads((ROOT/"artifacts/current/manifest.json").read_text(encoding="utf-8-sig"))
    checks={}
    rows=[]
    for p in source["partitions"]:
        path=SOURCE/p["file"];checks["sha256_"+p["period"]]=sha(path)==p["sha256"]
        rows.extend(pq.read_table(path).to_pylist())
    actual=calculate(rows)
    for k,value in actual.items():checks["independent_"+k]=value==(manifest["checks"][k] if k=="quarantine_rows" else manifest["kpis"][k])
    checks["source_count"]=len(rows)==source["rows"]
    checks["source_ordinals_unique"]=len({r["source_row"] for r in rows})==len(rows)
    del rows
    with duckdb.connect(str(ROOT/"runtime/retail.duckdb"),read_only=True) as c:
        checks["all_dim_references"]=c.execute("""SELECT count(*) FROM gold.fact_retail_line f LEFT JOIN gold.dim_date d USING(date_key) LEFT JOIN gold.dim_product p USING(product_code) LEFT JOIN gold.dim_country n USING(country_key) LEFT JOIN gold.dim_customer u USING(customer_key) LEFT JOIN gold.dim_line_kind l USING(line_kind) WHERE d.date_key IS NULL OR p.product_code IS NULL OR n.country_key IS NULL OR (f.customer_key IS NOT NULL AND u.customer_key IS NULL) OR l.line_kind IS NULL""").fetchone()[0]==0
        checks["canonical_labels_match_silver"]=c.execute("""WITH label_counts AS (SELECT stock_code,trim(description) label,count(*) FILTER(WHERE line_kind='sale') sale_uses,count(*) occurrences FROM silver.lines WHERE nullif(trim(description),'') IS NOT NULL GROUP BY stock_code,trim(description)), preferred AS (SELECT stock_code,label FROM label_counts QUALIFY row_number() OVER(PARTITION BY stock_code ORDER BY sale_uses DESC,occurrences DESC,label)=1) SELECT count(*) FROM gold.dim_product p LEFT JOIN preferred s ON p.product_code=s.stock_code WHERE p.product_label<>coalesce(s.label,p.product_code)""").fetchone()[0]==0
        checks["gold_unique_ids"]=c.execute("SELECT count(*)=count(DISTINCT line_id) FROM gold.fact_retail_line").fetchone()[0]
        uat=[]
        for label,where in [("All","TRUE"),("UK","country_key='United Kingdom'"),("France","country_key='France'"),("Nov 2011","period='2011-11'"),("UK Nov","country_key='United Kingdom' AND period='2011-11'")]:
            r=c.execute(f"""SELECT count(*),sum(gross_4dp),sum(cancel_4dp),sum(net_4dp),count(DISTINCT invoice_no) FILTER(WHERE line_kind='sale'),count(DISTINCT customer_key) FILTER(WHERE line_kind='sale') FROM gold.fact_retail_line WHERE {where}""").fetchone()
            uat.append([label,*r])
    with sqlite3.connect(ROOT/"runtime/operational_replay.sqlite") as s:
        checks["oltp_source_row_count"]=s.execute("SELECT count(*) FROM transactions").fetchone()[0]==source["rows"]
    with (ROOT/"docs/uat_expected.csv").open("w",newline="",encoding="utf-8") as f:
        w=csv.writer(f);w.writerow(["context","line_rows","gross_4dp","cancel_4dp","net_4dp","sale_invoices","known_sale_customers"]);w.writerows(uat)
    visual_count,model_format,source_mode,csv_path=check_powerbi(ROOT,source["rows"],checks)
    output={"source":"UCI public retail lines","independent_metrics":actual,"checks":checks,"passed":sum(bool(v) for v in checks.values()),"total":len(checks),"visuals":visual_count,"powerbi_model_format":model_format,"powerbi_source_mode":source_mode,"powerbi_csv_path":csv_path,"native_powerbi_executed":False}
    (ROOT/"docs/validation.json").write_text(json.dumps(output,indent=2)+"\n")
    print(output);assert all(checks.values())
if __name__=="__main__":main()
