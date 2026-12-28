"""Render a portable interactive aggregate-only HTML report; no external assets."""
import argparse,json
from pathlib import Path

TEMPLATE="""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>AnalytIQ | Retail intelligence</title>
<style>
:root{color-scheme:light;--ink:#142c3b;--muted:#516778;--line:#d9e5e8;--accent:#147f78;--pale:#eaf5f3}
*{box-sizing:border-box}body{font:16px/1.5 system-ui,sans-serif;margin:0;background:#f2f6f7;color:var(--ink)}
main{max-width:1220px;margin:auto;padding:34px 22px 72px}
header{display:flex;justify-content:space-between;align-items:flex-start;gap:20px;flex-wrap:wrap}
.eyebrow{text-transform:uppercase;letter-spacing:.15em;font-size:12px;font-weight:750;color:var(--accent)}
h1{font-size:clamp(28px,4vw,48px);letter-spacing:-.045em;margin:0}h2{margin:0;font-size:20px}p{margin:8px 0;color:var(--muted)}
.badge{padding:7px 12px;border-radius:7px;background:var(--pale);color:var(--accent);font-weight:700;font-size:12px}
.notice{border-left:4px solid var(--accent);padding:12px 16px;background:white;margin:24px 0}
.cards{display:grid;grid-template-columns:repeat(auto-fit,minmax(170px,1fr));gap:14px;margin-bottom:22px}
.card,section.panel{padding:18px;background:white;border:1px solid var(--line);border-radius:13px}
.card span{display:block;font-size:13px;color:var(--muted)}.card strong{font-size:26px;font-weight:750;letter-spacing:-.04em}
.controls{display:flex;gap:12px;flex-wrap:wrap;margin:15px 0}label{font-size:13px;color:var(--muted);display:grid;gap:5px}
select{padding:9px;border:1px solid var(--line);border-radius:6px;background:white;min-width:180px;color:var(--ink)}
.bar-row{display:grid;grid-template-columns:minmax(88px,150px) 1fr minmax(90px,120px);gap:12px;align-items:center;margin:9px 0;font-size:13px}
.track{height:17px;background:#edf1f2;border-radius:4px;overflow:hidden}.fill{background:var(--accent);height:100%;border-radius:4px}
.value{text-align:right;font-variant-numeric:tabular-nums}.table-wrap{overflow:auto;max-height:420px;margin-top:20px}
table{border-collapse:collapse;width:100%;font-variant-numeric:tabular-nums;font-size:14px;white-space:nowrap}th,td{text-align:right;padding:10px;border-bottom:1px solid var(--line)}th:first-child,td:first-child{text-align:left}th{position:sticky;top:0;background:#f5f8f8}
footer{margin-top:26px;font-size:12px;color:var(--muted)}@media(max-width:520px){main{padding:24px 12px}.bar-row{grid-template-columns:95px 1fr 80px;gap:6px}.card strong{font-size:23px}}
</style></head><body><main><header><div><div class="eyebrow">AnalytIQ · portfolio analysis</div><h1>Retail intelligence</h1><p id="period"></p></div><div class="badge">AGGREGATE PREVIEW</div></header>
<div class="notice"><strong>Recorded values, not recognized revenue.</strong><p id="source"></p><p>Synthetic data only; no real company performance is implied. Historical source monetary units are unspecified. Native Power BI report is not included.</p></div>
<div id="cards" class="cards"></div>
<section class="panel"><h2>Explore business performance</h2><p>Choose a breakdown and metric. Tables are independent aggregates, not cross-filtered order records.</p>
<div class="controls"><label>Breakdown<select id="dim"><option value="category">Category</option><option value="region">Region</option><option value="segment">Customer segment</option><option value="order_month">Order month</option><option value="status">Delivery status</option></select></label>
<label>Metric<select id="metric"><option value="recorded_sales">Recorded sales</option><option value="recorded_profit">Recorded profit</option><option value="orders">Orders</option><option value="delivered_recorded_sales">Delivered recorded sales</option><option value="returned_or_cancelled_pct">Return / cancel rate</option></select></label></div>
<div id="chart" aria-label="Bar chart" role="img"></div><div class="table-wrap"><table><thead><tr><th>Group</th><th>Orders</th><th>Recorded sales</th><th>Recorded profit</th><th>Margin</th><th>Delivered orders</th></tr></thead><tbody id="rows"></tbody></table></div>
</section><footer>Generated from a JSON aggregate report by the Python pipeline. This is a browser preview, not a Power BI .pbix file. Source limitations apply to all insights.</footer></main>
<script type="application/json" id="report">__REPORT__</script>
<script>
const r=JSON.parse(document.getElementById('report').textContent);
const el=id=>document.getElementById(id);
const fmt=(v,k='')=>v===null||v===undefined?'N/A':new Intl.NumberFormat('en-US',{maximumFractionDigits:2}).format(v)+(k.endsWith('_pct')?'%':'');
function node(tag,cls,txt){const x=document.createElement(tag);if(cls)x.className=cls;if(txt!==undefined)x.textContent=txt;return x}
el('period').textContent=r.date_min+' to '+r.date_max+' · '+fmt(r.metrics.orders)+' orders';
el('source').textContent=r.source;
for(const [k,label] of [['recorded_sales','Recorded sales'],['recorded_profit','Recorded profit'],['recorded_profit_margin_pct','Weighted margin'],['delivered_order_pct','Delivered orders'],['returned_or_cancelled_pct','Returned / cancelled']]){let div=node('div','card');div.append(node('span','',label),node('strong','',fmt(r.metrics[k],k)));el('cards').append(div)}
function draw(){let d=el('dim').value,k=el('metric').value,rows=[...r.breakdowns[d]];if(d!=='order_month')rows.sort((a,b)=>(b[k]??0)-(a[k]??0));const max=Math.max(1,...rows.map(x=>Math.abs(x[k]??0)));el('chart').replaceChildren();el('rows').replaceChildren();for(let x of rows){let bar=node('div','bar-row');let track=node('div','track'),fill=node('div','fill');fill.style.width=Math.min(100,Math.abs(x[k]??0)/max*100)+'%';if(x[k]<0)fill.style.background='#a74831';track.append(fill);bar.append(node('span','',x.label),track,node('span','value',fmt(x[k],k)));el('chart').append(bar);let tr=node('tr');for(let v of [x.label,fmt(x.orders),fmt(x.recorded_sales),fmt(x.recorded_profit),fmt(x.recorded_profit_margin_pct,'_pct'),fmt(x.delivered_orders)])tr.append(node('td','',v));el('rows').append(tr)}}
el('dim').addEventListener('change',draw);el('metric').addEventListener('change',draw);draw();
</script></body></html>"""

def render(report:dict)->str:
    data=json.dumps(report,ensure_ascii=True,allow_nan=False).replace("<","\\u003c")
    return TEMPLATE.replace("__REPORT__",data)

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--report",type=Path,required=True);p.add_argument("--out",type=Path,required=True)
    a=p.parse_args();a.out.parent.mkdir(parents=True,exist_ok=True)
    a.out.write_text(render(json.loads(a.report.read_text(encoding="utf-8"))),encoding="utf-8")
