{{
config(
materialized='incremental'
)
}}

WITH raw_derived_me AS (
  WITH monthly_economics AS (
    SELECT mu.*
        , COALESCE(str,0) + COALESCE(ltr,0) as total_rev
        , sum(total_rev) over (partition by mu.unit_id ORDER BY mu.month_date rows BETWEEN unbounded preceding AND current row) AS cumulative_rev
        , sum(total_rev) over (partition by mu.unit_id ORDER BY mu.month_date rows BETWEEN unbounded preceding AND current row) > 0 AS has_earned_revenue
    FROM (
        SELECT mu.unit_id
          , mu.month_date
          , (COALESCE(mu.total_rev,0) - COALESCE(mu.ltr,0)) as str_rev
          , case when date_trunc('year',mu.month_date) = '2019-01-01' then COALESCE(nl.ltr,0) else COALESCE(mu.ltr,0) end as ltr_rev
          , case when u.building_ref_adj = 'MIA - COLL250' then 'Collins' else u.source end as source_adj
          , sum(str_rev) over (partition by mu.month_date,source_adj) as total_str
          , sum(ltr_rev) over (partition by mu.month_date) as total_ltr
          , case when source_adj = 'Partnership' then n.str_partnership
                when source_adj = 'Collins' then n.str_collins
                else n.str_leasing end as netsuite_str
          , n.netsuite_ltr
          , case when netsuite_str is null then str_rev
                else (str_rev / total_str) * netsuite_str end as str
          , case when n.netsuite_ltr is null or date_trunc('year',mu.month_date) = '2019-01-01' then ltr_rev
                else (ltr_rev / total_ltr) * n.netsuite_ltr end as ltr
          , COALESCE(mu.rent,0) as rent
          -- , CASE WHEN mu.unit_id = t1.unit_id THEN (rent*0.8525) ELSE mu.rent END AS rent_tax_adj
          , (-rs.monthly_rent / COALESCE(ce.rate,1)) AS rent_adjusted
          , CASE WHEN mu.unit_id = t1.unit_id THEN (rent_adjusted*0.8525) ELSE rent_adjusted END AS rent_tax_adj	  	
          , NULL as count_bookings
          , mu.implied_units
          , NULL as is_mature
       FROM dashboards.monthly_unit_economics_old mu
          LEFT JOIN dashboards.units_derived u ON mu.unit_id = u.id
          LEFT JOIN dashboards.rent_schedule_monthly rs ON mu.month_date = rs.date AND mu.unit_id = rs.unit_id
          LEFT JOIN dashboards.currency_exchange_monthly ce ON u.currency = ce.base AND ce.target = 'USD'
            AND ce.dt = (CASE WHEN mu.month_date <= date_trunc('month',current_date) THEN mu.month_date ELSE date_trunc('month',current_date) END)
          LEFT JOIN utils.temp_montreal_adj_rent t1 ON mu.unit_id = t1.unit_id
          LEFT JOIN (select month_date, ltr as netsuite_ltr, str_partnership, str_leasing, str_collins from dashboards.ue_model_netsuite_inputs_partnership) n on n.month_date = mu.month_date
          LEFT JOIN dashboards.ue_model_netsuite_inputs_ltr nl on nl.month_date = mu.month_date and nl.unit_id = mu.unit_id
          WHERE u.city <> 'North Pole'
       --  	AND month_date < LEAST(CURRENT_DATE, u.approx_dead_date)
       ORDER BY unit_id, mu.month_date
      ) mu
  )
  
  SELECT
   me.*,
   min(month_date) over (partition by unit_id) AS first_month,
   datediff('month', first_month, month_date) AS months_live,
   count(CASE WHEN COALESCE(str, 0) = 0 THEN unit_id END) over (partition by unit_id ORDER BY month_date rows BETWEEN unbounded preceding AND current row) AS no_revenue,
   (months_live - COALESCE(no_revenue, 0)) AS adj_months_live,
   ('Q' || date_part('quarter', first_month) || '-' || date_part('year', first_month)) AS cohort
  FROM
    monthly_economics me
  WHERE
   COALESCE(cumulative_rev, 0) <> 0
  ORDER BY 1,3
),

raw_derived_me_adj AS (
  SELECT 
     me.unit_id,
     me.month_date,
     coalesce(ramp.ramp_index/100,1) AS adj_ramp_index,
     (me.str / COALESCE(adj_ramp_index,1)) AS dr_monthly_rev,
     coalesce(si.value/100,1) AS adj_seasonal_factor,
     (me.str / adj_seasonal_factor) AS sa_rev,
     (coalesce(me.str / COALESCE(adj_ramp_index,1) / adj_seasonal_factor,0)) + COALESCE(ltr,0) AS dr_ds_monthly_rev,
     (AVG(CASE WHEN dr_ds_monthly_rev > 0 THEN dr_ds_monthly_rev END) OVER (partition by me.unit_id ORDER BY me.months_live, unit_id ROWS BETWEEN 11 PRECEDING AND CURRENT ROW) * 12) AS adj_rev,
     (AVG(CASE WHEN me.rent_tax_adj <= -500 THEN me.rent_tax_adj END) OVER (partition by me.unit_id ORDER BY me.months_live ROWS BETWEEN 11 PRECEDING AND CURRENT ROW) * 12) as historical_rent,
     (AVG(CASE WHEN me.rent_tax_adj <= -500 THEN me.rent_tax_adj END) OVER (partition by me.unit_id ORDER BY me.months_live ROWS BETWEEN CURRENT ROW AND 11 following) * 12) as ntm_rent,
     CASE 
       --     WHEN (COALESCE(me.rent_tax_adj,0) = 0 OR me.months_live <= 3) THEN ntm_rent ELSE historical_rent END AS rent_at_model,
              WHEN ((COALESCE(me.rent_tax_adj,0) = 0 OR me.months_live <= 3) AND ntm_rent <> 0) THEN ntm_rent 
              ELSE historical_rent    
              END AS rent_at_model,
      (adj_rev + rent_at_model) as gross_profit,
      (AVG(CASE WHEN COALESCE(sa_rev,0) + COALESCE(ltr,0) > 0 THEN COALESCE(sa_rev,0) + COALESCE(ltr,0) END) OVER (partition by me.unit_id ORDER BY me.months_live, unit_id ROWS BETWEEN 11 PRECEDING AND CURRENT ROW) * 12) AS adj_rev_ds,
      (AVG(CASE WHEN COALESCE(dr_monthly_rev,0) + COALESCE(ltr,0) > 0 THEN COALESCE(dr_monthly_rev,0) + COALESCE(ltr,0) END) OVER (partition by me.unit_id ORDER BY me.months_live, unit_id ROWS BETWEEN 11 PRECEDING AND CURRENT ROW) * 12) AS adj_rev_dr,
      (AVG(CASE WHEN COALESCE(me.str,0) + COALESCE(ltr,0) > 0 THEN COALESCE(me.str,0) + COALESCE(ltr,0) END) OVER (partition by me.unit_id ORDER BY me.months_live, unit_id ROWS BETWEEN 11 PRECEDING AND CURRENT ROW) * 12) AS adj_rev_nr_ns,
      (AVG(rent_tax_adj) OVER (partition by me.unit_id ORDER BY me.months_live ROWS BETWEEN 11 PRECEDING AND CURRENT ROW) * 12) as historical_rent_na
  FROM raw_derived_me me
    LEFT JOIN utils.temp_ramp_data ramp ON me.adj_months_live = ramp.months_live
    LEFT JOIN dashboards.units_derived u ON me.unit_id = u.id
--update here to include new seasonality index for Dublin, Dubai, Edinburgh, Savannah, and San Antonio
    LEFT JOIN utils.temp_seasonality_index_test si ON u.city = si.city
      AND u.br_count = si.br_count
      AND EXTRACT(month from me.month_date) = si.month
  WHERE me.months_live > 0
  --and month_date < LEAST(CURRENT_DATE,approx_dead_date)
  ORDER BY me.unit_id ASC, me.month_date ASC
)

SELECT me.*,
    adj_ramp_index,
    dr_monthly_rev,
    adj_seasonal_factor,
    sa_rev,
    dr_ds_monthly_rev,
    adj_rev,
    historical_rent,
    ntm_rent,
    rent_at_model,
    gross_profit,
    adj_rev_ds,
    adj_rev_dr,
    adj_rev_nr_ns,
    historical_rent_na,
    to_date('{{run_started_at.strftime("%Y%m%d")}}', 'YYYYMMDD') as snapshot_date
FROM raw_derived_me me
LEFT JOIN raw_derived_me_adj me_adj ON me.unit_id = me_adj.unit_id AND me_adj.month_date = me.month_date