# DAX measures

| Measure | Formula | Meaning and unit |
| --- | --- | --- |
| Energy MWh | `DIVIDE(SUM(FactGeneration[ac_kwh]), 1000)` | AC energy exported. MWh. |
| Expected MWh | `DIVIDE(SUM(FactGeneration[expected_kwh]), 1000)` | Reference irradiation x DC capacity x assumed target PR 0.78. MWh. |
| Actual vs Expected % | `DIVIDE([Energy MWh], [Expected MWh])` | Above 100% beats the benchmark. |
| Installed Capacity MW | `DIVIDE(SUM(DimInverter[ac_kw]), 1000)` | AC capacity. Not additive over time. |
| Avg Daily MWh | `DIVIDE([Energy MWh], DISTINCTCOUNT(FactGeneration[date]))` | MWh per day. |
| Specific Yield kWh/kWp | `DIVIDE(SUM(FactGeneration[ac_kwh]), SUM(DimInverter[dc_kwp]))` | Energy per installed DC kWp for the selected period. |
| Performance Ratio % | `DIVIDE(SUM(FactGeneration[ac_kwh]), SUM(FactGeneration[reference_kwh]))` | AC energy / (DC kWp x plane-of-array kWh/m2). |
| CUF % | `DIVIDE(SUM(FactGeneration[ac_kwh]), SUM(FactGeneration[capacity_kwh]))` | AC energy / (AC capacity x 24 h). |
| Availability % | `1 - DIVIDE(SUM(FactGeneration[downtime_h]), COUNTROWS(FactGeneration) * 11)` | Time based, 11 daylight hours a day assumed. |
| Downtime Hours | `SUM(FactGeneration[downtime_h])` | Inverter-hours lost. |
| Downtime Loss MWh | `DIVIDE(SUM(FactGeneration[downtime_loss_kwh]), 1000)` | Energy lost to outages. MWh. |
| DC Energy MWh | `DIVIDE(SUM(FactGeneration[dc_kwh]), 1000)` | DC input energy. MWh. |
| Conversion Efficiency % | `DIVIDE([Energy MWh], [DC Energy MWh])` | AC / DC. |
| Plants Reporting | `COUNTROWS(SUMMARIZE(FactGeneration, DimInverter[plant_id]))` | Plants with data. |
| PR Gap vs Plant | `VAR PlantPR = CALCULATE([Performance Ratio %], ALL(DimInverter), VALUES(DimInverter[plant_id])) RETURN [Performance Ratio %] - PlantPR` | Inverter PR minus its plant PR. |
| Status Colour | `IF([PR Gap vs Plant] < -0.02, "#E5534B", "#3FB27F")` | Conditional colour. |
| Title Overview | `"Executive Overview: " & SELECTEDVALUE(DimPlant[state], "All states")` | Dynamic title. |
| Avg POA kWh/m2 | `AVERAGE(FactWeather[poa_kwh_m2])` | Daily plane-of-array irradiation. |
| Avg Ambient C | `AVERAGE(FactWeather[ambient_c])` | deg C |
| Avg Module C | `AVERAGE(FactWeather[module_c])` | deg C |
| Rain mm | `SUM(FactWeather[rain_mm])` | Summed over selected plants. |
| Event Hours | `SUM(FactDowntime[hours])` | Downtime hours from the event log; use it to split by cause. |
