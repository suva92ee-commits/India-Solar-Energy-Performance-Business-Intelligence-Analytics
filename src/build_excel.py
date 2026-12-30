"""Four Excel reports with live formulas, built from the SYNTHETIC data."""
from pathlib import Path
import pandas as pd
from openpyxl import Workbook
from openpyxl.chart import BarChart, LineChart, Reference
from openpyxl.formatting.rule import CellIsRule, ColorScaleRule
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter as L
from openpyxl.worksheet.datavalidation import DataValidation

ROOT = Path(__file__).resolve().parents[1]
P, OUT = ROOT/"data/processed", ROOT/"excel"
NAVY, INPUT, BAD = (PatternFill("solid", fgColor=c) for c in ("0B1F3A","FFF2CC","F4CCCC"))
NOTE = "SYNTHETIC demonstration data. Fictional plants; not measurements from any real solar plant."

def read(n): return pd.read_csv(P/f"{n}.csv", parse_dates=["date"] if n.startswith("fact") else None)

def sheet(wb, title, cols, widths=18):
    ws = wb.create_sheet(title)
    ws["A1"], ws["A1"].font = NOTE, Font(italic=True, color="C00000")
    for i, c in enumerate(cols, 1):
        cell = ws.cell(2, i, c)
        cell.font, cell.fill, cell.alignment = Font(bold=True, color="FFFFFF"), NAVY, Alignment(wrap_text=True, vertical="center")
        ws.column_dimensions[L(i)].width = widths
    ws.freeze_panes = "B3"
    return ws

def data(wb, title, df):
    """Data sheet; returns {column: absolute range}."""
    ws = sheet(wb, title, list(df.columns))
    for r in df.itertuples(index=False):
        ws.append([None if pd.isna(v) else (v.to_pydatetime() if isinstance(v, pd.Timestamp) else v) for v in r])
    last = len(df)+2
    for i, c in enumerate(df.columns, 1):
        if c in ("date","month"):
            for r in range(3, last+1): ws.cell(r, i).number_format = "dd-mmm-yy"
    ws.auto_filter.ref = f"A2:{L(len(df.columns))}{last}"
    return {c: f"'{title}'!${L(i)}$3:${L(i)}${last}" for i, c in enumerate(df.columns, 1)}

def fmt(ws, r, mapping):
    for col, f in mapping.items(): ws[f"{col}{r}"].number_format = f

def bar(ws, title, col, first, last, anchor, cat_col=1):
    ch = BarChart(); ch.title, ch.width, ch.height = title, 20, 8
    ch.add_data(Reference(ws, min_col=col, min_row=first-1, max_row=last), titles_from_data=True)
    ch.set_categories(Reference(ws, min_col=cat_col, min_row=first, max_row=last))
    ch.x_axis.delete = ch.y_axis.delete = False
    ws.add_chart(ch, anchor)

def new():
    wb = Workbook(); wb.remove(wb.active); return wb

def quality():
    wb = new()
    raw = pd.read_csv(ROOT/"data/raw/generation_raw.csv", parse_dates=["date"])[["date","inverter_id","ac_kwh","dc_kwh"]]
    s = sheet(wb, "Summary", ["Check","Result"], 34)
    r = data(wb, "Raw_Data", raw)
    ws = wb["Raw_Data"]; ws.cell(2,5,"duplicate_flag").font = Font(bold=True)
    for i in range(3, len(raw)+3):   # data is sorted, so a repeat sits next to its original
        ws.cell(i,5, f"=IF(AND(A{i}=A{i-1},B{i}=B{i-1}),1,0)")
    last = len(raw)+2
    for row in [("Raw rows", f"=ROWS({r['date']})"), ("Duplicate rows", f"=SUM(Raw_Data!$E$3:$E${last})"),
                ("Missing AC values", f"=COUNTBLANK({r['ac_kwh']})"), ("Clean rows", "=B3-B4"),
                ("Missing share", "=IFERROR(B5/B3,0)")]:
        s.append(row)
    s["B7"].number_format = "0.00%"
    wb.save(OUT/"Solar_Data_Quality_Report.xlsx")

def plant_daily():
    g = read("fact_generation").merge(read("dim_inverter")[["inverter_id","plant_id"]], on="inverter_id")
    return g.groupby(["date","plant_id"], as_index=False)[["ac_kwh","expected_kwh","reference_kwh","capacity_kwh","downtime_h","downtime_loss_kwh"]].sum()

def performance():
    wb = new(); plants = read("dim_plant")
    cols = ["Plant","State","AC MW","DC MWp","Energy (MWh)","Expected (MWh)","Actual vs expected","PR","CUF","Specific yield (kWh/kWp)","Availability","Rank by PR"]
    ws = sheet(wb, "Plant_KPIs", cols)
    r = data(wb, "Daily_Data", plant_daily())
    last = len(plants)+2
    for n, p in enumerate(plants.itertuples(), 3):
        S = lambda c: f'SUMIFS({r[c]},{r["plant_id"]},$A{n})'
        ws.append([p.plant_id, p.state, p.ac_mw, p.dc_mwp, f"={S('ac_kwh')}/1000", f"={S('expected_kwh')}/1000",
                   f"=IFERROR(E{n}/F{n},0)", f"=IFERROR({S('ac_kwh')}/{S('reference_kwh')},0)",
                   f"=IFERROR({S('ac_kwh')}/{S('capacity_kwh')},0)", f"=IFERROR(E{n}/D{n},0)",
                   f'=IFERROR(1-{S("downtime_h")}/(COUNTIFS({r["plant_id"]},$A{n})*10*11),0)', f"=RANK(H{n},$H$3:$H${last})"])
        fmt(ws, n, {"E":"#,##0","F":"#,##0","G":"0.0%","H":"0.0%","I":"0.0%","J":"#,##0","K":"0.00%"})
    ws.conditional_formatting.add(f"H3:H{last}", ColorScaleRule(start_type="min", start_color="F8CBAD", end_type="max", end_color="C6EFCE"))
    bar(ws, "Energy by plant (MWh)", 5, 3, last, "A14")
    bar(ws, "Performance Ratio by plant", 8, 3, last, "A31")
    wb.save(OUT/"Solar_Energy_Performance_Analysis.xlsx")

def inverter():
    wb = new(); inv = read("dim_inverter")
    g = read("fact_generation")
    g["month"] = g.date.dt.to_period("M").dt.to_timestamp()
    mon = g.groupby(["month","inverter_id"], as_index=False)[["ac_kwh","dc_kwh","reference_kwh","downtime_h","downtime_loss_kwh"]].sum()
    ws = sheet(wb, "Inverter_Ranking", ["Inverter","Plant","AC (MWh)","DC to AC efficiency","PR","Downtime (h)","Downtime loss (MWh)","PR gap vs plant","Rank in plant","Status"])
    look = sheet(wb, "Lookup", ["Field","Value"], 28)
    r = data(wb, "Monthly_Data", mon)
    last = len(inv)+2
    ws["L2"], ws["M2"] = "Flag if PR trails plant by more than", 0.02
    ws["M2"].number_format, ws["M2"].fill = "0.0%", INPUT
    ws.column_dimensions["L"].width = 36
    for n, i in enumerate(inv.itertuples(), 3):
        S = lambda c: f'SUMIFS({r[c]},{r["inverter_id"]},$A{n})'
        ws.append([i.inverter_id, i.plant_id, f"={S('ac_kwh')}/1000", f"=IFERROR({S('ac_kwh')}/{S('dc_kwh')},0)",
                   f"=IFERROR({S('ac_kwh')}/{S('reference_kwh')},0)", f"={S('downtime_h')}", f"={S('downtime_loss_kwh')}/1000",
                   f"=E{n}-AVERAGEIFS($E$3:$E${last},$B$3:$B${last},B{n})",
                   f'=COUNTIFS($B$3:$B${last},B{n},$E$3:$E${last},">"&E{n})+1',
                   f'=IF(H{n}<-$M$2,"Investigate","Normal")'])
        fmt(ws, n, {"C":"#,##0","D":"0.00%","E":"0.0%","F":"0.0","G":"#,##0.0","H":"+0.0%;-0.0%"})
    ws.conditional_formatting.add(f"J3:J{last}", CellIsRule(operator="equal", formula=['"Investigate"'], fill=BAD))
    look.append(["Select inverter", "RJ02-INV07"]); look["B3"].fill = INPUT
    dv = DataValidation(type="list", formula1=f"=Inverter_Ranking!$A$3:$A${last}"); look.add_data_validation(dv); dv.add("B3")
    for n, (label, c, f) in enumerate([("AC (MWh)","C","#,##0"),("Efficiency","D","0.00%"),("PR","E","0.0%"),("Downtime (h)","F","0.0"),("Status","J","General")], 4):
        look.append([label, f'=IFERROR(INDEX(Inverter_Ranking!${c}$3:${c}${last},MATCH($B$3,Inverter_Ranking!$A$3:$A${last},0)),"Not found")'])
        look[f"B{n}"].number_format = f
    look.append(["State (XLOOKUP, Excel 2021 or 365)", None])
    look["B9"] = '=_xlfn.XLOOKUP(LEFT($B$3,4),Plants!$A$3:$A$11,Plants!$C$3:$C$11,"Not found")'
    data(wb, "Plants", read("dim_plant"))
    wb.save(OUT/"Inverter_Performance_Report.xlsx")

def monthly():
    wb = new(); plants = read("dim_plant")
    d = plant_daily(); months = sorted(d.date.dt.to_period("M").dt.to_timestamp().unique())
    rv = sheet(wb, "Review", ["KPI","Selected month","Previous month","Change"], 24)
    tr = sheet(wb, "Monthly_Trend", ["Month","Energy (MWh)","Expected (MWh)","PR","CUF","Downtime loss (MWh)"])
    mx = sheet(wb, "Plant_by_Month", ["Month"]+list(plants.plant_id), 13)
    r = data(wb, "Daily_Data", d)
    last = len(months)+2
    for n, m in enumerate(months, 3):
        crit = f'{r["date"]},">="&$A{n},{r["date"]},"<"&EDATE($A{n},1)'
        S = lambda c: f"SUMIFS({r[c]},{crit})"
        tr.append([pd.Timestamp(m).to_pydatetime(), f"={S('ac_kwh')}/1000", f"={S('expected_kwh')}/1000",
                   f"=IFERROR({S('ac_kwh')}/{S('reference_kwh')},0)", f"=IFERROR({S('ac_kwh')}/{S('capacity_kwh')},0)", f"={S('downtime_loss_kwh')}/1000"])
        fmt(tr, n, {"A":"mmm-yy","B":"#,##0","C":"#,##0","D":"0.0%","E":"0.0%","F":"#,##0"})
        mx.append([pd.Timestamp(m).to_pydatetime()] + [f'=SUMIFS({r["ac_kwh"]},{r["plant_id"]},{L(c)}$2,{crit})/1000' for c in range(2, len(plants)+2)])
        mx[f"A{n}"].number_format = "mmm-yy"
        for c in range(2, len(plants)+2): mx.cell(n, c).number_format = "#,##0"
    mx.conditional_formatting.add(f"B3:{L(len(plants)+1)}{last}", ColorScaleRule(start_type="min", start_color="FFFFFF", end_type="max", end_color="F5C518"))
    ch = LineChart(); ch.title, ch.width, ch.height = "Actual vs expected (MWh)", 24, 9
    ch.add_data(Reference(tr, min_col=2, max_col=3, min_row=2, max_row=last), titles_from_data=True)
    ch.set_categories(Reference(tr, min_col=1, min_row=3, max_row=last))
    ch.x_axis.number_format = "mmm-yy"; ch.x_axis.delete = ch.y_axis.delete = False
    tr.add_chart(ch, "A17")
    rv.append(["Select month", pd.Timestamp(months[-1]).to_pydatetime()]); rv["B3"].fill, rv["B3"].number_format = INPUT, "mmm-yy"
    dv = DataValidation(type="list", formula1=f"=Monthly_Trend!$A$3:$A${last}"); rv.add_data_validation(dv); dv.add("B3")
    rv["C3"], rv["C3"].number_format = "=EDATE(B3,-1)", "mmm-yy"
    for n, (label, col, f) in enumerate([("Energy (MWh)","B","#,##0"),("Expected (MWh)","C","#,##0"),("PR","D","0.0%"),("CUF","E","0.0%"),("Downtime loss (MWh)","F","#,##0")], 4):
        look = lambda x: f'=IFERROR(INDEX(Monthly_Trend!${col}$3:${col}${last},MATCH({x}$3,Monthly_Trend!$A$3:$A${last},0)),"n/a")'
        rv.append([label, look("B"), look("C"), f'=IFERROR(B{n}/C{n}-1,"n/a")'])
        fmt(rv, n, {"B":f,"C":f,"D":"+0.0%;-0.0%"})
    wb.save(OUT/"Monthly_Business_Review.xlsx")

if __name__ == "__main__":
    for f in (quality, performance, inverter, monthly): f()
    print("done")
