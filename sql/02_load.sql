\copy dim_plant FROM 'data/processed/dim_plant.csv' CSV HEADER
\copy dim_inverter FROM 'data/processed/dim_inverter.csv' CSV HEADER
\copy fact_generation FROM 'data/processed/fact_generation.csv' CSV HEADER
\copy fact_weather FROM 'data/processed/fact_weather.csv' CSV HEADER
\copy fact_downtime FROM 'data/processed/fact_downtime.csv' CSV HEADER
\copy fact_maintenance FROM 'data/processed/fact_maintenance.csv' CSV HEADER
