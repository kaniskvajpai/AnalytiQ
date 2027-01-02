"""Validate published PBIP/PBIR JSON with Microsoft's own schema documents.

Needs network and jsonschema. Does not load the Power BI engine or model.bim.
"""
from __future__ import annotations
import argparse, hashlib, json
from pathlib import Path
from urllib.parse import urlparse
from urllib.request import Request, urlopen
from jsonschema import validators
from referencing import Registry, Resource
from referencing.jsonschema import DRAFT7

ROOT=Path(__file__).resolve().parents[1]
BASE=ROOT/"powerbi_retail"
cache={}
def retrieve(url):
    parsed=urlparse(url)
    if parsed.scheme!="https" or parsed.netloc!="developer.microsoft.com" or not parsed.path.startswith("/json-schemas/fabric/"):
        raise ValueError("Schema resolution restricted to Microsoft Fabric JSON definitions")
    if url not in cache:
        with urlopen(Request(url,headers={"User-Agent":"AnalytiQ-Schema-Check/1.0"}),timeout=25) as r:
            if not r.url.startswith("https://developer.microsoft.com/"):
                raise ValueError("Unexpected schema redirect")
            data=r.read()
        cache[url]=(json.loads(data),hashlib.sha256(data).hexdigest())
    return Resource.from_contents(cache[url][0],default_specification=DRAFT7)

def validate(base):
    reg=Registry(retrieve=retrieve)
    checked=[];errors=[]
    for p in sorted(base.rglob("*")):
        if not p.is_file() or p.suffix not in {".json",".pbip",".pbir",".pbism"}:continue
        data=json.loads(p.read_text(encoding="utf-8"))
        uri=data.get("$schema")
        if not uri:continue
        schema=retrieve(uri).contents
        validator=validators.validator_for(schema)(schema,registry=reg)
        issues=list(validator.iter_errors(data))
        checked.append({"file":str(p.relative_to(base)),"schema":uri,"status":"FAIL" if issues else "PASS"})
        errors.extend({"file":str(p.relative_to(base)),"path":list(i.absolute_path),"message":i.message} for i in issues)
    return {"checked_files":len(checked),"errors":errors,"status":"FAIL" if errors else "PASS","files":checked,
            "schemas":[{"url":u,"sha256":v[1]} for u,v in sorted(cache.items())],
            "scope":"Microsoft published JSON schema validation; no model.bim or DAX/M engine execution"}
if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--base",type=Path,default=BASE);p.add_argument("--out",type=Path,required=True)
    a=p.parse_args()
    result=validate(a.base)
    a.out.write_text(json.dumps(result,indent=2)+"\n",encoding="utf-8")
    print(result["status"],result["checked_files"],len(result["errors"]),"schemas",len(result["schemas"]))
    if result["errors"]: print(json.dumps(result["errors"],indent=2));raise SystemExit(1)
