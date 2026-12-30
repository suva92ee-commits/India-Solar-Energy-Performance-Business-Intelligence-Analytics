"""Generate powerbi/SolarAnalytics.pbip (semantic model + five report pages) with the data embedded."""
import base64, hashlib, json, shutil, uuid, zlib
from pathlib import Path
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
P, PBI = ROOT/"data/processed", ROOT/"powerbi"
NAME = "SolarAnalytics"
REP, SM = PBI/f"{NAME}.Report", PBI/f"{NAME}.SemanticModel"
BASE = "https://developer.microsoft.com/json-schemas/fabric/"
hid = lambda s: hashlib.sha1(s.encode()).hexdigest()[:20]

def write(path, obj):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(obj, indent=1, ensure_ascii=False), encoding="utf-8")

# ---------- semantic model ----------
TYPES = {"text":("string","type text"), "int":("int64","Int64.Type"), "num":("double","type number"), "date":("dateTime","type date")}

def m_table(df, types):
    rows = df.astype(object).where(df.notna(), None).values.tolist()
    rows = [[None if v is None else str(v) for v in r] for r in rows]
    comp = zlib.compressobj(9, zlib.DEFLATED, -15)
    blob = base64.b64encode(comp.compress(json.dumps(rows, separators=(",",":")).encode()) + comp.flush()).decode()
    cols = ", ".join(f'#"{c}" = _t' for c in df.columns)
    typed = ", ".join(f'{{"{c}", {TYPES[types[c]][1]}}}' for c in df.columns)
    return ["let",
            f'    Source = Table.FromRows(Json.Document(Binary.Decompress(Binary.FromText("{blob}", BinaryEncoding.Base64), Compression.Deflate)), let _t = ((type nullable text) meta [Serialized.Text = true]) in type table [{cols}]),',
            f'    Typed = Table.TransformColumnTypes(Source, {{{typed}}}, "en-US")', "in", "    Typed"]

def table(name, df, types, measures=None, extra=None):
    cols = []
    for c in df.columns:
        col = {"name":c, "dataType":TYPES[types[c]][0], "sourceColumn":c, "summarizeBy":"none"}
        if types[c] == "date": col["formatString"] = "dd-MMM-yy"
        if extra and c in extra: col.update(extra[c])
        cols.append(col)
    t = {"name":name, "columns":cols, "partitions":[{"name":name, "mode":"import", "source":{"type":"m", "expression":m_table(df, types)}}]}
    if measures:
        t["measures"] = [{"name":n, "expression":e, "formatString":f, "description":d} for n,e,f,d in measures]
    return t

def auto_types(df):
    return {c: "date" if c in ("date","Date") else "int" if df[c].dtype.kind in "iu" else "num" if df[c].dtype.kind=="f" else "text" for c in df.columns}

F = "FactGeneration"
MEASURES = [
 ("Energy MWh", f"DIVIDE(SUM({F}[ac_kwh]), 1000)", "#,0", "AC energy exported. MWh."),
 ("Expected MWh", f"DIVIDE(SUM({F}[expected_kwh]), 1000)", "#,0", "Reference irradiation x DC capacity x assumed target PR 0.78. MWh."),
 ("Actual vs Expected %", "DIVIDE([Energy MWh], [Expected MWh])", "0.0%", "Above 100% beats the benchmark."),
 ("Installed Capacity MW", "DIVIDE(SUM(DimInverter[ac_kw]), 1000)", "#,0", "AC capacity. Not additive over time."),
 ("Avg Daily MWh", "DIVIDE([Energy MWh], DISTINCTCOUNT(FactGeneration[date]))", "#,0.0", "MWh per day."),
 ("Specific Yield kWh/kWp", f"DIVIDE(SUM({F}[ac_kwh]), SUM(DimInverter[dc_kwp]))", "#,0", "Energy per installed DC kWp for the selected period."),
 ("Performance Ratio %", f"DIVIDE(SUM({F}[ac_kwh]), SUM({F}[reference_kwh]))", "0.0%", "AC energy / (DC kWp x plane-of-array kWh/m2)."),
 ("CUF %", f"DIVIDE(SUM({F}[ac_kwh]), SUM({F}[capacity_kwh]))", "0.0%", "AC energy / (AC capacity x 24 h)."),
 ("Availability %", f"1 - DIVIDE(SUM({F}[downtime_h]), COUNTROWS({F}) * 11)", "0.00%", "Time based, 11 daylight hours a day assumed."),
 ("Downtime Hours", f"SUM({F}[downtime_h])", "#,0", "Inverter-hours lost."),
 ("Downtime Loss MWh", f"DIVIDE(SUM({F}[downtime_loss_kwh]), 1000)", "#,0", "Energy lost to outages. MWh."),
 ("DC Energy MWh", f"DIVIDE(SUM({F}[dc_kwh]), 1000)", "#,0", "DC input energy. MWh."),
 ("Conversion Efficiency %", "DIVIDE([Energy MWh], [DC Energy MWh])", "0.00%", "AC / DC."),
 ("Plants Reporting", f"COUNTROWS(SUMMARIZE({F}, DimInverter[plant_id]))", "0", "Plants with data."),
 ("PR Gap vs Plant", "VAR PlantPR = CALCULATE([Performance Ratio %], ALL(DimInverter), VALUES(DimInverter[plant_id])) RETURN [Performance Ratio %] - PlantPR", "+0.0%;-0.0%;0.0%", "Inverter PR minus its plant PR."),
 ("Status Colour", 'IF([PR Gap vs Plant] < -0.02, "#E5534B", "#3FB27F")', "", "Conditional colour."),
 ("Title Overview", '"Executive Overview: " & SELECTEDVALUE(DimPlant[state], "All states")', "", "Dynamic title."),
]
WEATHER_MEASURES = [
 ("Avg POA kWh/m2", "AVERAGE(FactWeather[poa_kwh_m2])", "0.00", "Daily plane-of-array irradiation."),
 ("Avg Ambient C", "AVERAGE(FactWeather[ambient_c])", "0.0", "deg C"),
 ("Avg Module C", "AVERAGE(FactWeather[module_c])", "0.0", "deg C"),
 ("Rain mm", "SUM(FactWeather[rain_mm])", "#,0", "Summed over selected plants."),
]

DOWNTIME_MEASURES = [("Event Hours", "SUM(FactDowntime[hours])", "#,0", "Downtime hours from the event log; use it to split by cause.")]

def build_model():
    read = lambda n: pd.read_csv(P/f"{n}.csv")
    d = pd.date_range("2025-12-01","2026-11-30")
    season = {12:"Winter",1:"Winter",2:"Winter",3:"Pre-monsoon",4:"Pre-monsoon",5:"Pre-monsoon",6:"Monsoon",7:"Monsoon",8:"Monsoon",9:"Monsoon",10:"Post-monsoon",11:"Post-monsoon"}
    date = pd.DataFrame({"Date":d.strftime("%Y-%m-%d"), "Month":d.strftime("%b %y"), "MonthNo":d.year*100+d.month, "Season":[season[m] for m in d.month]})
    dfs = {"DimDate":date, "DimPlant":read("dim_plant"), "DimInverter":read("dim_inverter"), "FactGeneration":read("fact_generation"),
           "FactWeather":read("fact_weather"), "FactDowntime":read("fact_downtime"), "FactMaintenance":read("fact_maintenance")}
    tables = []
    for n, df in dfs.items():
        meas = MEASURES if n==F else WEATHER_MEASURES if n=="FactWeather" else DOWNTIME_MEASURES if n=="FactDowntime" else None
        t = table(n, df, auto_types(df), meas, {"Month":{"sortByColumn":"MonthNo"}} if n=="DimDate" else None)
        if n=="DimDate":
            t["dataCategory"] = "Time"; t["columns"][0]["isKey"] = True
        tables.append(t)
    rel = [("DimInverter","plant_id","DimPlant","plant_id"), (F,"inverter_id","DimInverter","inverter_id"), (F,"date","DimDate","Date"),
           ("FactWeather","plant_id","DimPlant","plant_id"), ("FactWeather","date","DimDate","Date"),
           ("FactDowntime","inverter_id","DimInverter","inverter_id"), ("FactDowntime","date","DimDate","Date"),
           ("FactMaintenance","plant_id","DimPlant","plant_id"), ("FactMaintenance","date","DimDate","Date")]
    model = {"compatibilityLevel":1567, "model":{"culture":"en-US", "defaultPowerBIDataSourceVersion":"powerBI_V3", "sourceQueryCulture":"en-US",
             "tables":tables, "relationships":[{"name":str(uuid.uuid5(uuid.NAMESPACE_URL, "".join(r))), "fromTable":r[0], "fromColumn":r[1], "toTable":r[2], "toColumn":r[3]} for r in rel],
             "annotations":[{"name":"__PBI_TimeIntelligenceEnabled","value":"0"}]}}
    write(SM/"model.bim", model)
    write(SM/"definition.pbism", {"$schema":BASE+"item/semanticModel/definitionProperties/1.0.0/schema.json", "version":"4.0", "settings":{}})

# ---------- report ----------
def lit(v): return {"expr":{"Literal":{"Value":v}}}
def solid(c): return {"solid":{"color":lit(f"'{c}'")}}
HOME = {m[0]:F for m in MEASURES} | {m[0]:"FactWeather" for m in WEATHER_MEASURES} | {"Event Hours":"FactDowntime"}

def proj(ref):
    """'Table.column' is a column, a bare name is a measure."""
    if ref in HOME:
        e, p, kind = HOME[ref], ref, "Measure"
    else:
        (e, p), kind = ref.split(".",1), "Column"
    return {"field":{kind:{"Expression":{"SourceRef":{"Entity":e}},"Property":p}}, "queryRef":f"{e}.{p}", "nativeQueryRef":p}

def vis(kind, xywh, title=None, roles=None, objects=None):
    v = {"visualType":kind, "drillFilterOtherVisuals":True}
    if roles: v["query"] = {"queryState":{k:{"projections":[proj(r) for r in refs]} for k,refs in roles.items()}}
    if objects: v["objects"] = objects
    if title:
        text = {"expr":proj(title[1:])["field"]} if title.startswith("=") else lit(f"'{title}'")
        v["visualContainerObjects"] = {"title":[{"properties":{"show":lit("true"),"text":text}}]}
    return xywh, v

def textbox(xywh, text, size="11pt", colour="#FFFFFF"):
    return vis("textbox", xywh, objects={"general":[{"properties":{"paragraphs":[{"textRuns":[{"value":text,"textStyle":{"fontSize":size,"color":colour}}]}]}}]})

def slicer(xywh, column, title):
    return vis("slicer", xywh, title, {"Values":[column]}, {"data":[{"properties":{"mode":lit("'Dropdown'")}}]})

def common(title):
    return [textbox((16,10,520,46), title, "18pt", "#F5C518"),
            vis("pageNavigator", (548,12,716,40)),
            slicer((16,62,250,66), "DimPlant.state", "State"), slicer((278,62,250,66), "DimPlant.plant_name", "Plant"),
            slicer((540,62,250,66), "DimDate.Month", "Month"),
            textbox((808,78,456,36), "SYNTHETIC demonstration data. Fictional plants.", "10pt", "#E5A0A0")]

def cards(names):
    w = (1248 - 12*(len(names)-1)) // len(names)
    return [vis("cardVisual", (16+i*(w+12),140,w,104), None, {"Data":[n]}) for i,n in enumerate(names)]

def grid(i): return [(16,256,618,222),(646,256,618,222),(16,490,618,222),(646,490,618,222)][i]

def cat(kind, i, title, category, values, series=None):
    roles = {"Category":[category], "Y":values}
    if series: roles["Series"] = [series]
    return vis(kind, grid(i), title, roles)

PAGES = [
 ("Executive Overview",
  cards(["Installed Capacity MW","Energy MWh","Avg Daily MWh","Specific Yield kWh/kWp","Availability %","Plants Reporting"]) + [
  vis("lineChart", grid(0), "=Title Overview", {"Category":["DimDate.Month"],"Y":["Energy MWh","Expected MWh"]}),
  cat("clusteredBarChart",1,"Energy by state (MWh)","DimPlant.state",["Energy MWh"]),
  cat("clusteredColumnChart",2,"Actual vs expected by plant (MWh)","DimPlant.plant_id",["Energy MWh","Expected MWh"]),
  cat("donutChart",3,"Energy share by state","DimPlant.state",["Energy MWh"])]),
 ("Plant Performance",
  cards(["Performance Ratio %","CUF %","Specific Yield kWh/kWp","Actual vs Expected %"]) + [
  cat("clusteredColumnChart",0,"Installed capacity (MW)","DimPlant.plant_id",["Installed Capacity MW"]),
  cat("clusteredColumnChart",1,"Specific yield (kWh/kWp)","DimPlant.plant_id",["Specific Yield kWh/kWp"]),
  vis("tableEx", grid(2), "Plant performance and underperformance", {"Values":["DimPlant.plant_id","DimPlant.state","Energy MWh","Performance Ratio %","CUF %","Actual vs Expected %"]}),
  cat("lineChart",3,"Monthly Performance Ratio","DimDate.Month",["Performance Ratio %"])]),
 ("Inverter Analytics",
  cards(["Energy MWh","DC Energy MWh","Conversion Efficiency %","Performance Ratio %"]) + [
  cat("clusteredColumnChart",0,"DC vs AC energy by plant (MWh)","DimPlant.plant_id",["DC Energy MWh","Energy MWh"]),
  cat("clusteredBarChart",1,"Conversion efficiency by inverter","DimInverter.inverter_id",["Conversion Efficiency %"]),
  vis("tableEx", (16,490,1248,222), "Inverter ranking (sort by PR Gap vs Plant to find low output)", {"Values":["DimInverter.inverter_id","Energy MWh","Performance Ratio %","PR Gap vs Plant","Conversion Efficiency %","Downtime Hours"]})]),
 ("Weather and Solar Resource",
  cards(["Avg POA kWh/m2","Avg Ambient C","Avg Module C","Rain mm"]) + [
  cat("lineChart",0,"Irradiation by month","DimDate.Month",["Avg POA kWh/m2"]),
  cat("lineChart",1,"Ambient and module temperature","DimDate.Month",["Avg Ambient C","Avg Module C"]),
  vis("scatterChart", grid(2), "Irradiation vs energy (plant-month)", {"Category":["DimDate.Month"],"Series":["DimPlant.plant_id"],"X":["Avg POA kWh/m2"],"Y":["Energy MWh"]}),
  cat("clusteredColumnChart",3,"Seasonal Performance Ratio","DimDate.Season",["Performance Ratio %"])]),
 ("Operations and Maintenance",
  cards(["Downtime Hours","Downtime Loss MWh","Availability %","Actual vs Expected %"]) + [
  cat("clusteredBarChart",0,"Downtime hours by cause","FactDowntime.cause",["Event Hours"]),
  cat("clusteredColumnChart",1,"Downtime loss by plant (MWh)","DimPlant.plant_id",["Downtime Loss MWh"]),
  vis("tableEx", grid(2), "Maintenance events", {"Values":["FactMaintenance.date","FactMaintenance.plant_id","FactMaintenance.maintenance_type","FactMaintenance.activity"]}),
  textbox(grid(3), "Actions: 1) Inspect inverters flagged on Inverter Analytics. 2) Compare GJ01 cleaning interval with other plants. 3) Review recurring trip and cooling faults. Verify each on site before acting.", "12pt")]),
]

def build_report():
    pages, ids = REP/"definition/pages", []
    for title, visuals in PAGES:
        pid = hid(title); ids.append(pid)
        write(pages/pid/"page.json", {"$schema":BASE+"item/report/definition/page/2.1.0/schema.json","name":pid,"displayName":title,"displayOption":"FitToPage","height":720,"width":1280})
        for n, ((x,y,w,h), v) in enumerate(common(title) + visuals):
            vid = hid(f"{title}{n}")
            write(pages/pid/"visuals"/vid/"visual.json", {"$schema":BASE+"item/report/definition/visualContainer/2.7.0/schema.json","name":vid,
                  "position":{"x":x,"y":y,"z":n*100,"width":w,"height":h,"tabOrder":n*100},"visual":v})
    write(pages/"pages.json", {"$schema":BASE+"item/report/definition/pagesMetadata/1.0.0/schema.json","pageOrder":ids,"activePageName":ids[0]})
    write(REP/"definition/version.json", {"$schema":BASE+"item/report/definition/versionMetadata/1.0.0/schema.json","version":"2.0.0"})
    ver = {"visual":"2.6.0","report":"3.1.0","page":"2.3.0"}
    write(REP/"definition/report.json", {"$schema":BASE+"item/report/definition/report/3.2.0/schema.json",
        "themeCollection":{"baseTheme":{"name":"CY26SU02","reportVersionAtImport":ver,"type":"SharedResources"},
                           "customTheme":{"name":"SolarNavy.json","reportVersionAtImport":ver,"type":"RegisteredResources"}},
        "resourcePackages":[{"name":"SharedResources","type":"SharedResources","items":[{"name":"CY26SU02","path":"BaseThemes/CY26SU02.json","type":"BaseTheme"}]},
                            {"name":"RegisteredResources","type":"RegisteredResources","items":[{"name":"SolarNavy.json","path":"SolarNavy.json","type":"CustomTheme"}]}],
        "settings":{"useStylableVisualContainerHeader":True,"defaultDrillFilterOtherVisuals":True,"useEnhancedTooltips":True}})
    for sub, src, dst in [("SharedResources/BaseThemes", PBI/"assets/CY26SU02.json", "CY26SU02.json"), ("RegisteredResources", PBI/"theme.json", "SolarNavy.json")]:
        (REP/"StaticResources"/sub).mkdir(parents=True, exist_ok=True)
        shutil.copy(src, REP/"StaticResources"/sub/dst)
    write(REP/"definition.pbir", {"$schema":BASE+"item/report/definitionProperties/2.0.0/schema.json","version":"4.0","datasetReference":{"byPath":{"path":f"../{NAME}.SemanticModel"}}})

def main():
    for d in (REP, SM): shutil.rmtree(d, ignore_errors=True)
    build_model(); build_report()
    for folder, kind in [(REP,"Report"),(SM,"SemanticModel")]:
        write(folder/".platform", {"$schema":BASE+"gitIntegration/platformProperties/2.0.0/schema.json","metadata":{"type":kind,"displayName":NAME},
              "config":{"version":"2.0","logicalId":str(uuid.uuid5(uuid.NAMESPACE_URL, NAME+kind))}})
    write(PBI/f"{NAME}.pbip", {"$schema":BASE+"pbip/pbipProperties/1.0.0/schema.json","version":"1.0","artifacts":[{"report":{"path":f"{NAME}.Report"}}],"settings":{"enableAutoRecovery":True}})
    md = ["# DAX measures","","| Measure | Formula | Meaning and unit |","| --- | --- | --- |"]
    md += [f"| {n} | `{e}` | {d} |" for n,e,_,d in MEASURES+WEATHER_MEASURES+DOWNTIME_MEASURES]
    (ROOT/"docs/dax_measures.md").write_text("\n".join(md)+"\n", encoding="utf-8")
    print("ok", sum(1 for _ in REP.rglob("visual.json")), "visuals")

if __name__ == "__main__": main()
