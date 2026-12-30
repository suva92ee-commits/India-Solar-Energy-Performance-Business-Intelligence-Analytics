-- SYNTHETIC data. From the repo root:  createdb solar && psql -d solar -f sql/01_schema.sql -f sql/02_load.sql -f sql/03_analysis.sql
DROP TABLE IF EXISTS fact_maintenance, fact_downtime, fact_weather, fact_generation, dim_inverter, dim_plant;
CREATE TABLE dim_plant (plant_id text PRIMARY KEY, plant_name text NOT NULL, state text NOT NULL,
  ac_mw numeric CHECK (ac_mw > 0), dc_mwp numeric CHECK (dc_mwp > 0));
CREATE TABLE dim_inverter (inverter_id text PRIMARY KEY, plant_id text NOT NULL REFERENCES dim_plant,
  ac_kw numeric, dc_kwp numeric);
-- Grain: inverter x day
CREATE TABLE fact_generation (date date, inverter_id text REFERENCES dim_inverter,
  ac_kwh numeric CHECK (ac_kwh >= 0), dc_kwh numeric, expected_kwh numeric, reference_kwh numeric, capacity_kwh numeric,
  downtime_h numeric CHECK (downtime_h BETWEEN 0 AND 11), downtime_loss_kwh numeric, is_imputed smallint,
  PRIMARY KEY (date, inverter_id));
-- Grain: plant x day
CREATE TABLE fact_weather (date date, plant_id text REFERENCES dim_plant, poa_kwh_m2 numeric, ambient_c numeric,
  module_c numeric, rain_mm numeric, PRIMARY KEY (date, plant_id));
-- Grain: outage event
CREATE TABLE fact_downtime (downtime_id int PRIMARY KEY, date date, inverter_id text REFERENCES dim_inverter,
  cause text, hours numeric, loss_kwh numeric);
-- Grain: work order (inverter_id empty for plant-wide cleaning)
CREATE TABLE fact_maintenance (work_order_id int PRIMARY KEY, date date, plant_id text REFERENCES dim_plant,
  inverter_id text REFERENCES dim_inverter, maintenance_type text, activity text, work_hours numeric);
