"""Generate native PBIR visuals and a co-located TMSL model after Microsoft CLI scaffold.

Requires an existing powerbi/AnalytIQ.pbip scaffold. Native Power BI runtime
verification must be performed in Windows Desktop.
"""
import base64,csv,gzip,json,uuid
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
BASE=ROOT/"powerbi"
REPORT=BASE/"AnalytIQ.Report"/"definition"
MODEL=BASE/"AnalytIQ.SemanticModel"
SCHEMA="https://developer.microsoft.com/json-schemas/fabric/item/report/definition/visualContainer/2.9.0/schema.json"

def save(p,obj):
    p.parent.mkdir(exist_ok=True,parents=True);p.write_text(json.dumps(obj,indent=2,ensure_ascii=True)+"\n",encoding="utf-8")

def model():
    payload=(ROOT/"sample_data"/"orders_for_powerbi.csv").read_bytes()
    encoded=base64.b64encode(gzip.compress(payload,mtime=0)).decode()
    literals=", ".join('"' + encoded[i:i+6000] + '"' for i in range(0,len(encoded),6000))
    names=next(csv.reader(payload.decode().splitlines()))
    type_map={n:("int64","Int64.Type") if n in ["order_key","order_to_ship_days","stock_left","reorder_quantity"] else
             ("double","type number") if n in ["recorded_sales","recorded_cost","recorded_profit"] else
             ("dateTime","type date") if n in ["order_date","ship_date"] else ("string","type text") for n in names}
    pairs=", ".join('{"'+n+'", '+type_map[n][1]+'}' for n in names)
    m=["let",f"    Embedded = Binary.Decompress(Binary.FromText(Text.Combine({{{literals}}}), BinaryEncoding.Base64), Compression.GZip),",
        '    Source = if Text.Trim(DataFilePath) = "" then Embedded else File.Contents(DataFilePath),',
        f'    Raw = Csv.Document(Source, [Delimiter=",", Columns={len(names)}, Encoding=65001, QuoteStyle=QuoteStyle.Csv]),',
        '    Headers = Table.PromoteHeaders(Raw, [PromoteAllScalars=true]),',
        f'    Typed = Table.TransformColumnTypes(Headers, {{{pairs}}}, "en-US")','in','    Typed']
    measures={
        "Orders":('DISTINCTCOUNT ( FactOrders[order_key] )',"#,0"),
        "Recorded Sales":('SUM ( FactOrders[recorded_sales] )',"#,0.00"),
        "Recorded Profit":('SUM ( FactOrders[recorded_profit] )',"#,0.00"),
        "Recorded Margin %":('DIVIDE ( [Recorded Profit], [Recorded Sales] )',"0.00%"),
        "Delivered Orders":('CALCULATE ( [Orders], KEEPFILTERS ( FactOrders[status] = "Delivered" ) )',"#,0"),
        "Delivered Order %":('DIVIDE ( [Delivered Orders], [Orders] )',"0.00%"),
        "Returned or Cancelled Orders":('CALCULATE ( [Orders], KEEPFILTERS ( FactOrders[status] IN { "Returned", "Cancelled" } ) )',"#,0"),
        "Return or Cancel %":('DIVIDE ( [Returned or Cancelled Orders], [Orders] )',"0.00%"),
        "Delivered Recorded Sales":('CALCULATE ( [Recorded Sales], KEEPFILTERS ( FactOrders[status] = "Delivered" ) )',"#,0.00"),
        "Delivered Recorded Profit":('CALCULATE ( [Recorded Profit], KEEPFILTERS ( FactOrders[status] = "Delivered" ) )',"#,0.00"),
        "Mean Order to Ship Days":('AVERAGE ( FactOrders[order_to_ship_days] )',"0.00"),
        "Stock Zero Rows":('CALCULATE ( [Orders], KEEPFILTERS ( FactOrders[stock_left] = 0 ) )',"#,0"),
        "Auto Reorder Rows":('CALCULATE ( [Orders], KEEPFILTERS ( FactOrders[auto_reorder] = "Yes" ) )',"#,0"),
    }
    cols=[{"name":n,"dataType":type_map[n][0],"sourceColumn":n,"summarizeBy":"none",**({"formatString":"yyyy-MM-dd"} if type_map[n][0]=="dateTime" else {})} for n in names]
    fact={"name":"FactOrders","columns":cols,"measures":[{"name":n,"expression":val[0],"formatString":val[1]} for n,val in measures.items()],"partitions":[{"name":"FactOrders","mode":"import","source":{"type":"m","expression":m}}]}
    dates={"name":"Date","dataCategory":"Time","columns":[
      {"name":"Date","dataType":"dateTime","sourceColumn":"Date","isKey":True,"formatString":"yyyy-MM-dd","summarizeBy":"none"},
      {"name":"Month","dataType":"string","sourceColumn":"Month","sortByColumn":"YearMonthSort","summarizeBy":"none"},
      {"name":"YearMonthSort","dataType":"int64","sourceColumn":"YearMonthSort","isHidden":True,"summarizeBy":"none"}],
      "partitions":[{"name":"Date","mode":"import","source":{"type":"m","expression":[
      "let","    Start = List.Min(FactOrders[order_date]),","    Finish = List.Max(FactOrders[order_date]),",
      '    Days = Table.FromList(List.Dates(Start, Duration.Days(Finish - Start) + 1, #duration(1,0,0,0)), Splitter.SplitByNothing(), {"Date"}),',
      '    Typed = Table.TransformColumnTypes(Days, {{"Date", type date}}),',
      '    Month = Table.AddColumn(Typed, "Month", each Date.ToText([Date], "yyyy-MM"), type text),',
      '    Sort = Table.AddColumn(Month, "YearMonthSort", each Date.Year([Date])*100+Date.Month([Date]), Int64.Type)',
      "in","    Sort"]}}]}
    result={"name":"AnalytIQ","compatibilityLevel":1600,"model":{"culture":"en-US","sourceQueryCulture":"en-US","defaultPowerBIDataSourceVersion":"powerBI_V3",
      "dataAccessOptions":{"legacyRedirects":True,"returnErrorValuesAsNull":True},"tables":[fact,dates],
      "relationships":[{"name":"OrderDate","fromTable":"FactOrders","fromColumn":"order_date","toTable":"Date","toColumn":"Date","crossFilteringBehavior":"oneDirection"}],
      "expressions":[{"name":"DataFilePath","kind":"m","expression":'"" meta [IsParameterQuery=true, Type="Text", IsParameterQueryRequired=false]'}]}}
    save(MODEL/"model.bim",result)
    save(MODEL/"definition.pbism",{"$schema":"https://developer.microsoft.com/json-schemas/fabric/item/semanticModel/definitionProperties/1.0.0/schema.json","version":"1.0","settings":{"qnaEnabled":False}})
    return result

def projection(kind,table,name):
    return {"field":{kind:{"Expression":{"SourceRef":{"Entity":table}},"Property":name}},"queryRef":f"{table}.{name}","nativeQueryRef":name}
def col(name,table="FactOrders"):return projection("Column",table,name)
def measure(name):return projection("Measure","FactOrders",name)

def visual(page,kind,roles,rect,title=None):
    name=uuid.uuid5(uuid.NAMESPACE_URL,page+kind+str(rect)).hex[:20]
    x,y,w,h=rect
    v={"visualType":kind,"query":{"queryState":{role:{"projections":projections} for role,projections in roles.items()}}}
    if title:
        v["visualContainerObjects"]={"title":[{"properties":{"show":{"expr":{"Literal":{"Value":"true"}}},"text":{"expr":{"Literal":{"Value":"'"+title.replace("'","''")+"'"}}}}}]}
    obj={"$schema":SCHEMA,"name":name,"position":{"x":x,"y":y,"width":w,"height":h,"z":y*10+x,"tabOrder":y*10+x},"visual":v}
    save(REPORT/"pages"/page/"visuals"/name/"visual.json",obj)

def build():
    model()
    page_meta=json.loads((REPORT/"pages"/"pages.json").read_text())
    first=page_meta["pageOrder"][0]
    other=[uuid.uuid5(uuid.NAMESPACE_URL,"analytiq-"+n).hex[:20] for n in ["segments","operations"]]
    pages=[first,*other]
    template=json.loads((REPORT/"pages"/first/"page.json").read_text())
    for p,title in zip(pages,["Executive overview (synthetic)","Categories & segments","Fulfilment & inventory"]):
        save(REPORT/"pages"/p/"page.json",{**template,"name":p,"displayName":title})
    save(REPORT/"pages"/"pages.json",{**page_meta,"pageOrder":pages,"activePageName":first})
    # 1280x720 canvas: a KPI strip, compact slicers, two main chart rows.
    def cards(p,names):visual(p,"cardVisual",{"Data":[measure(n) for n in names]},(24,20,1232,120))
    def slicers(p):
        for x,field in [(24,"region"),(438,"category"),(852,"segment")]:
            visual(p,"slicer",{"Values":[col(field)]},(x,152,404,94),field.title())
    def bar(p,field,metrics,rect,title):
        visual(p,"clusteredBarChart",{"Category":[col(field)],"Y":[measure(m) for m in metrics]},rect,title)
    cards(first,["Orders","Recorded Sales","Recorded Profit","Recorded Margin %","Delivered Order %"])
    slicers(first)
    visual(first,"lineChart",{"Category":[col("Month","Date")],"Y":[measure("Recorded Sales"),measure("Delivered Recorded Sales")]},(24,260,752,428),"Monthly recorded sales")
    bar(first,"category",["Recorded Profit"],(790,260,466,428),"Recorded profit by category")
    p=other[0];cards(p,["Recorded Sales","Recorded Profit","Recorded Margin %","Orders"]);slicers(p)
    for field,metric,rect,title in [
      ("region","Recorded Sales",(24,260,606,208),"Sales by region"),("category","Recorded Margin %",(644,260,612,208),"Weighted margin by category"),
      ("segment","Recorded Profit",(24,480,606,208),"Profit by customer segment"),("segment","Orders",(644,480,612,208),"Orders by customer segment")]:
        bar(p,field,[metric],rect,title)
    p=other[1];cards(p,["Orders","Delivered Orders","Return or Cancel %","Mean Order to Ship Days"]);slicers(p)
    bar(p,"status",["Orders"],(24,260,606,428),"Order status profile")
    bar(p,"region",["Delivered Recorded Sales"],(644,260,612,246),"Delivered subset by region")
    visual(p,"cardVisual",{"Data":[measure("Stock Zero Rows"),measure("Auto Reorder Rows")]},(644,520,612,168),"Stock-related row counts")

if __name__=="__main__":build()
