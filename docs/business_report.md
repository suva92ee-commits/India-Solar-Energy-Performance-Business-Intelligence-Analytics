# Business Intelligence Report (SYNTHETIC data)

## Executive summary
The fictional portfolio produced 1,170,980 MWh, 100.6% of benchmark, at 78.5% PR. The portfolio total hides four weak inverters.

## Business problem
Find where energy is lost and decide which assets to inspect first.

## Dataset and method
Nine plants, 90 inverters, 365 days, inverter-day grain. Raw extract: 32,925 rows; 75 duplicates removed; 120 missing AC values imputed from DC and each inverter's median efficiency.
PR = AC kWh / (DC kWp x plane-of-array kWh/m2). CUF = AC kWh / (AC kW x 24 h). Availability = 1 - downtime hours / (inverter-days x 11).

## Observations
| State | MWh | PR | CUF | Downtime loss (MWh) |
| --- | --- | --- | --- | --- |
| Rajasthan | 363,469 | 78.0% | 23.7% | 3,740 |
| Gujarat | 199,563 | 77.0% | 22.8% | 1,899 |
| Karnataka | 145,728 | 78.9% | 22.2% | 1,583 |
| Andhra Pradesh | 144,136 | 79.7% | 21.9% | 1,213 |
| Tamil Nadu | 93,268 | 78.1% | 21.3% | 950 |
| Telangana | 93,183 | 79.7% | 21.3% | 954 |
| Maharashtra | 92,862 | 79.5% | 21.2% | 882 |
| West Bengal | 38,772 | 79.4% | 17.7% | 692 |

- KA01-INV03, RJ02-INV07, TN01-INV09 and WB01-INV02 are 5.9 to 7.7 PR points below their plant.
- PR is lowest in April and May (76%) and highest in December, July and August (about 81%).
- Downtime loss by cause (MWh): grid outage 4,310; inverter trip 3,436; DC string fault 2,004; planned maintenance 1,193; cooling fan 972.

## Hypotheses to test (not proven by these tables)
- Gujarat's lower PR may come from its longer cleaning interval.
- The spring PR dip may be heat and soiling together.
- The weak inverters may have DC string or cooling problems.

## Operational risks
Grid outages, repeat inverter faults, soiling in dry months, low monsoon generation.

## Recommendations
1. Inspect the four flagged inverters: string currents, fault log, cooling.
2. Trial a shorter cleaning interval at GJ01 and compare PR before and after.
3. Record outage causes at source and review repeat trips monthly.
4. Schedule planned maintenance in low-irradiation periods or outside daylight.

## Limitations
Every value is synthetic. The patterns were built into the generator, so finding them shows the method works, not that any real plant behaves this way.
