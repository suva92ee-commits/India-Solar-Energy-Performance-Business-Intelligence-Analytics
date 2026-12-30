# Interview questions

**Is this real data?** No. I generated it for nine fictional plants, with errors and faults built in, to practise the full workflow.

**PR or CUF?** PR compares output with the sunlight received, so it judges plant health. CUF compares output with capacity running all day, so it also reflects location.

**Why is PR higher in the monsoon while energy is lower?** Less irradiation reduces energy; cooler modules lose less to temperature.

**How did you handle missing values?** Imputed AC from DC using that inverter's median efficiency, and flagged the rows.

**How did you avoid double counting?** Each fact table has a stated grain; weather is joined only after generation is aggregated to plant-day.

**What would you change with real data?** Measured plane-of-array irradiation, 15-minute readings, fault codes and tariffs.

# CV description (use only after you can explain every step)
Solar Performance Analytics (personal project, synthetic data): analysed a year of simulated inverter data for 9 plants (600 MW) with PostgreSQL, Python, Excel and Power BI; calculated PR, CUF, availability and downtime loss; identified four underperforming inverters.
