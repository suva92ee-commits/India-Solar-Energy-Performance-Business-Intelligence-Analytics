"""Create SYNTHETIC data for nine fictional solar plants. Nothing here is measured at a real plant.
Ranges are loosely calibrated to public Indian yield benchmarks; monthly shapes are assumptions."""
from pathlib import Path
import numpy as np, pandas as pd

ROOT = Path(__file__).resolve().parents[1]
rng = np.random.default_rng(2026)
DAYLIGHT_H, TARGET_PR, DC_AC = 11.0, 0.78, 1.25
dates = pd.date_range("2025-12-01", "2026-11-30")

# code, state, region, AC MW, annual plane-of-array irradiation kWh/m2
PLANTS = [("RJ01","Rajasthan","nw",100,2100),("RJ02","Rajasthan","nw",75,2080),("GJ01","Gujarat","nw",100,2050),
          ("TN01","Tamil Nadu","south",50,1900),("KA01","Karnataka","deccan",75,1950),("MH01","Maharashtra","deccan",50,1850),
          ("AP01","Andhra Pradesh","deccan",75,1920),("TS01","Telangana","deccan",50,1870),("WB01","West Bengal","east",25,1650)]
# Jan..Dec
SUN = {"nw":[.88,.98,1.10,1.15,1.17,1.05,.85,.83,.98,1.03,.90,.84], "south":[1.02,1.12,1.18,1.14,1.08,.93,.90,.94,.98,.90,.82,.86],
       "deccan":[1.03,1.10,1.17,1.17,1.15,.90,.80,.80,.92,1.00,.98,.98], "east":[.92,1.04,1.17,1.23,1.20,.90,.83,.84,.86,.98,.95,.90]}
TEMP = {"nw":[17,21,27,32,35,35,31,30,30,29,24,19], "south":[26,28,30,32,33,32,31,30,30,29,27,26],
        "deccan":[23,26,29,31,32,28,26,26,26,26,24,22], "east":[20,24,29,31,31,30,29,29,29,28,25,21]}
RAIN = {"nw":[0,0,0,.02,.04,.2,.45,.4,.2,.02,0,0], "south":[.08,.04,.04,.1,.15,.12,.2,.25,.3,.45,.45,.25],
        "deccan":[.01,.01,.04,.08,.12,.4,.6,.55,.4,.25,.08,.02], "east":[.03,.05,.1,.2,.35,.6,.75,.75,.6,.25,.04,.02]}
WEAK = {"RJ02-INV07":.91, "KA01-INV03":.92, "TN01-INV09":.90, "WB01-INV02":.93}

plants, inverters, weather, gen, down, maint = [], [], [], [], [], []
for code, state, region, mw, poa_year in PLANTS:
    plants.append((code, f"{state} Demo Plant {code}", state, mw, mw * DC_AC))
    m = dates.month.values - 1
    wet = rng.random(len(dates)) < np.array(RAIN[region])[m]
    base = poa_year / 365 * np.array(SUN[region])[m]
    poa = np.clip(base * np.where(wet, rng.uniform(.55,.85,len(dates)), 1.08) * rng.normal(1,.05,len(dates)), 1.0, 8.0)
    tamb = np.array(TEMP[region])[m] + rng.normal(0,1.5,len(dates)) - wet*2
    tmod = tamb + 3.6 * poa
    rain = np.where(wet, rng.gamma(2, 6, len(dates)), 0)
    weather += [(d, code, round(p,3), round(a,1), round(t,1), round(r,1)) for d,p,a,t,r in zip(dates,poa,tamb,tmod,rain)]

    # soiling builds up daily; rain or a cleaning round removes it
    cycle = 45 if code == "GJ01" else 15
    soil, dirt = np.zeros(len(dates)), 0.0
    for i, d in enumerate(dates):
        dirt = min(dirt + (.0022 if region == "nw" else .0012), .12)
        if rain[i] > 5: dirt *= .3
        if i % cycle == cycle - 1:
            dirt = .005
            maint.append((d, code, None, "Preventive", "Module cleaning", 8.0))
        soil[i] = dirt

    grid_out = {int(i): float(rng.uniform(1,4)) for i in rng.choice(len(dates), 6 if code != "WB01" else 12, replace=False)}
    for n in range(1, 11):
        inv = f"{code}-INV{n:02d}"
        ac_kw, kwp = mw*100, mw*100*DC_AC
        inverters.append((inv, code, ac_kw, kwp))
        health = WEAK.get(inv, rng.normal(1,.006))
        eff = .968 if inv in WEAK else rng.normal(.982,.002)
        faults = {int(i) for i in rng.choice(len(dates), rng.poisson(14 if inv in WEAK else 4), replace=False)}
        planned = {int(i) for i in rng.choice(len(dates), 2, replace=False)}
        for i, d in enumerate(dates):
            events = []
            if i in grid_out: events.append(("Grid outage", grid_out[i]))
            if i in faults:
                cause = str(rng.choice(["Inverter trip","DC string fault","Cooling fan failure"], p=[.55,.3,.15]))
                events.append((cause, float(rng.uniform(1,9))))
                maint.append((d, code, inv, "Corrective", f"Repair: {cause}", round(float(rng.uniform(1,5)),1)))
            if i in planned:
                events.append(("Planned maintenance", 2.0))
                maint.append((d, code, inv, "Preventive", "Inverter service", 2.0))
            total = min(sum(h for _,h in events), DAYLIGHT_H)
            temp_factor = 1 - .0035 * (tmod[i] - 45)
            potential = min(kwp*poa[i]*.815*temp_factor*(1-soil[i])*health*rng.normal(1,.012), ac_kw*DAYLIGHT_H)
            ac = potential * (1 - total/DAYLIGHT_H)
            dt_loss = potential - ac
            raw_sum = sum(h for _,h in events)
            for cause, h in events:
                share = h / raw_sum
                down.append((d, inv, cause, round(total*share,2), round(dt_loss*share,1)))
            gen.append((d, inv, round(ac,1), round(ac/eff,1), round(kwp*poa[i]*TARGET_PR,1), round(kwp*poa[i],1),
                        ac_kw*24, round(total,2), round(dt_loss,1)))

frames = {
 "dim_plant": pd.DataFrame(plants, columns=["plant_id","plant_name","state","ac_mw","dc_mwp"]),
 "dim_inverter": pd.DataFrame(inverters, columns=["inverter_id","plant_id","ac_kw","dc_kwp"]),
 "fact_weather": pd.DataFrame(weather, columns=["date","plant_id","poa_kwh_m2","ambient_c","module_c","rain_mm"]),
 "fact_downtime": pd.DataFrame(down, columns=["date","inverter_id","cause","hours","loss_kwh"]),
 "fact_maintenance": pd.DataFrame(maint, columns=["date","plant_id","inverter_id","maintenance_type","activity","work_hours"]),
}
frames["fact_downtime"].insert(0, "downtime_id", range(1, len(down)+1))
frames["fact_maintenance"].insert(0, "work_order_id", range(1, len(maint)+1))
g = pd.DataFrame(gen, columns=["date","inverter_id","ac_kwh","dc_kwh","expected_kwh","reference_kwh","capacity_kwh","downtime_h","downtime_loss_kwh"])

# A deliberately dirty extract, so the cleaning step has real work to do
dirty = g.copy()
dirty.loc[rng.choice(len(g), 120, replace=False), "ac_kwh"] = np.nan
dirty = pd.concat([dirty, dirty.sample(75, random_state=1)]).sort_values(["date","inverter_id"])
dirty.to_csv(ROOT/"data/raw/generation_raw.csv", index=False, date_format="%Y-%m-%d")
for name, f in frames.items():
    f.to_csv(ROOT/f"data/processed/{name}.csv", index=False, date_format="%Y-%m-%d")
print({k: len(v) for k,v in frames.items()}, "raw generation rows:", len(dirty))
