# Data dictionary (all SYNTHETIC)

| Table | Grain | Key columns |
| --- | --- | --- |
| dim_plant | plant | plant_id, plant_name, state, ac_mw (MW), dc_mwp (MWp) |
| dim_inverter | inverter | inverter_id, plant_id, ac_kw, dc_kwp |
| fact_generation | inverter x day | see below |
| fact_weather | plant x day | poa_kwh_m2, ambient_c, module_c, rain_mm |
| fact_downtime | outage event | cause, hours, loss_kwh |
| fact_maintenance | work order | maintenance_type, activity, work_hours; inverter_id empty for plant-wide cleaning |

## fact_generation
| Column | Unit | Meaning |
| --- | --- | --- |
| ac_kwh, dc_kwh | kWh | Inverter output and input |
| expected_kwh | kWh | reference_kwh x 0.78 |
| reference_kwh | kWh | DC kWp x irradiation |
| capacity_kwh | kWh | AC kW x 24 |
| downtime_h | h | Daylight hours lost, at most 11 |
| downtime_loss_kwh | kWh | Potential energy lost to downtime |
| is_imputed | 0/1 | AC value recovered during cleaning |
