"""Clean data/raw/generation_raw.csv into the analysis fact table."""
from pathlib import Path
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
raw = pd.read_csv(ROOT/"data/raw/generation_raw.csv")
dups = int(raw.duplicated(["date","inverter_id"]).sum())
g = raw.drop_duplicates(["date","inverter_id"]).copy()
missing = g.ac_kwh.isna()
# recover missing AC from DC using that inverter's own median efficiency
eff = (g.ac_kwh / g.dc_kwh.where(g.dc_kwh > 0)).groupby(g.inverter_id).transform("median")
g.loc[missing, "ac_kwh"] = (g.dc_kwh * eff)[missing].round(1)
g["is_imputed"] = missing.astype(int)
g.to_csv(ROOT/"data/processed/fact_generation.csv", index=False)
pd.DataFrame({"check":["Raw rows","Duplicate rows removed","Missing AC values imputed","Clean rows"],
              "value":[len(raw), dups, int(missing.sum()), len(g)]}).to_csv(ROOT/"data/processed/data_quality.csv", index=False)
print(len(raw), dups, int(missing.sum()), len(g))
