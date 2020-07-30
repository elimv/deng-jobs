{{
config(
materialized='incremental'
)
}}

SELECT 
	 me.*,
	 coalesce(ramp.ramp_index/100,1) AS adj_ramp_index,
	 (me.str / COALESCE(adj_ramp_index,1)) AS dr_monthly_rev,
	 coalesce(si.value/100,1) AS adj_seasonal_factor,
	 (me.str / adj_seasonal_factor) AS sa_rev,
	 (coalesce(me.str / COALESCE(adj_ramp_index,1) / adj_seasonal_factor,0)) + COALESCE(ltr,0) AS dr_ds_monthly_rev,
	 (AVG(CASE WHEN dr_ds_monthly_rev > 0 THEN dr_ds_monthly_rev END) OVER (partition by me.unit_id ORDER BY me.months_live, unit_id ROWS BETWEEN 11 PRECEDING AND CURRENT ROW) * 12) AS adj_rev,
	 (AVG(CASE WHEN me.rent_tax_adj <= -500 THEN me.rent_tax_adj END) OVER(partition by me.unit_id ORDER BY me.months_live ROWS BETWEEN 11 PRECEDING AND CURRENT ROW) * 12) as historical_rent,
	 (AVG(CASE WHEN me.rent_tax_adj <= -500 THEN me.rent_tax_adj END) OVER(partition by me.unit_id ORDER BY me.months_live ROWS BETWEEN CURRENT ROW AND 11 following) * 12) as ntm_rent,
	 CASE 
     --     WHEN (COALESCE(me.rent_tax_adj,0) = 0 OR me.months_live <= 3) THEN ntm_rent ELSE historical_rent END AS rent_at_model,
            WHEN ((COALESCE(me.rent_tax_adj,0) = 0 OR me.months_live <= 3) AND ntm_rent <> 0) THEN ntm_rent
            ELSE historical_rent
            END AS rent_at_model,
		(adj_rev + rent_at_model) as gross_profit,
	  to_date('{{run_started_at.strftime("%Y%m%d")}}', 'YYYYMMDD') as snapshot_date
  FROM dashboards.raw_derived_me me
	LEFT JOIN utils.temp_ramp_data ramp ON me.adj_months_live = ramp.months_live
	LEFT JOIN dashboards.units_derived u ON me.unit_id = u.id
	LEFT JOIN utils.temp_seasonality_index si ON u.city = si.city
 	 	AND u.br_count = si.br_count
 	 	AND EXTRACT(month from me.month_date) = si.month
WHERE me.months_live > 0
--and month_date < LEAST(CURRENT_DATE,approx_dead_date)
ORDER BY me.unit_id ASC, me.month_date ASC
