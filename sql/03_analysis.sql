-- 1. Total energy
SELECT round(sum(ac_kwh)/1000) AS total_mwh FROM fact_generation;

-- 2. Daily energy
SELECT date, round(sum(ac_kwh)/1000, 1) AS mwh FROM fact_generation GROUP BY date ORDER BY date;

-- 3. Monthly energy and change on the previous month
WITH m AS (SELECT date_trunc('month', date)::date AS month, sum(ac_kwh)/1000 AS mwh FROM fact_generation GROUP BY 1)
SELECT month, round(mwh) AS mwh, round(100*(mwh/lag(mwh) OVER (ORDER BY month) - 1), 1) AS mom_pct FROM m ORDER BY 1;

-- 4 & 5. State and plant performance (join at inverter grain, then aggregate; dimensions never fan out the fact)
SELECT p.state, p.plant_id, round(sum(g.ac_kwh)/1000) AS mwh,
       round(100*sum(g.ac_kwh)/sum(g.reference_kwh), 2) AS pr_pct,
       round(100*sum(g.ac_kwh)/sum(g.capacity_kwh), 2) AS cuf_pct
FROM fact_generation g JOIN dim_inverter i USING (inverter_id) JOIN dim_plant p USING (plant_id)
GROUP BY 1, 2 ORDER BY pr_pct DESC;

-- 6, 7 & 12. Inverter ranking, efficiency and flag
WITH inv AS (
  SELECT i.plant_id, g.inverter_id, sum(g.ac_kwh)/sum(g.reference_kwh) AS pr,
         sum(g.ac_kwh)/sum(g.dc_kwh) AS efficiency
  FROM fact_generation g JOIN dim_inverter i USING (inverter_id) GROUP BY 1, 2),
cmp AS (
  SELECT *, pr - avg(pr) OVER (PARTITION BY plant_id) AS pr_gap,
         rank() OVER (PARTITION BY plant_id ORDER BY pr DESC) AS plant_rank FROM inv)
SELECT plant_id, inverter_id, round(100*pr, 2) AS pr_pct, round(100*efficiency, 2) AS efficiency_pct,
       round(100*pr_gap, 2) AS gap_points, plant_rank,
       CASE WHEN pr_gap < -0.02 THEN 'Investigate' ELSE 'Normal' END AS status
FROM cmp ORDER BY pr_gap;

-- 8 & 9. Irradiation and module temperature against PR (aggregate generation to plant-day first)
WITH pd AS (
  SELECT g.date, i.plant_id, sum(g.ac_kwh) AS ac, sum(g.reference_kwh) AS ref
  FROM fact_generation g JOIN dim_inverter i USING (inverter_id) GROUP BY 1, 2)
SELECT width_bucket(w.module_c, 30, 60, 6) AS temp_band, count(*) AS plant_days,
       round(avg(w.module_c), 1) AS module_c, round(avg(w.poa_kwh_m2), 2) AS poa,
       round(100*sum(pd.ac)/sum(pd.ref), 2) AS pr_pct
FROM pd JOIN fact_weather w USING (date, plant_id) GROUP BY 1 ORDER BY 1;

-- 10 & 11. Downtime and loss by cause
SELECT cause, count(*) AS events, round(sum(hours)) AS hours, round(sum(loss_kwh)/1000) AS loss_mwh
FROM fact_downtime GROUP BY 1 ORDER BY loss_mwh DESC;

-- Subquery: inverters with above-average downtime
SELECT inverter_id, round(sum(downtime_h), 1) AS hours FROM fact_generation GROUP BY 1
HAVING sum(downtime_h) > (SELECT sum(downtime_h)/count(DISTINCT inverter_id) FROM fact_generation)
ORDER BY hours DESC LIMIT 10;
