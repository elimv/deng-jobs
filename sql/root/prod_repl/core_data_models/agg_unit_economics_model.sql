 {{
    config(
        materialized="table",
        schema = "staging"
    )
}}

WITH raw_derived_me AS ( 
  SELECT
   me.*,
   CASE WHEN me.unit_id = nvl(t1.unit_id,0) THEN (me.expected_rent_pam_amount*0.8525) ELSE me.expected_rent_pam_amount END AS rent_tax_adj,
   min(month_date) over (partition by me.unit_id) AS first_month,
   datediff('month', first_month, month_date) AS months_live,
   count(CASE WHEN COALESCE(non_lease_total, 0) = 0 THEN me.unit_id END) over (partition by me.unit_id ORDER BY month_date rows BETWEEN unbounded preceding AND current row) AS no_revenue,
   (months_live - COALESCE(no_revenue, 0)) AS adj_months_live,
   ('Q' || date_part('quarter', first_month) || '-' || date_part('year', first_month)) AS cohort
  FROM
  (SELECT *
  , sum(total_rev) over (partition by unit_id ORDER BY month_date rows BETWEEN unbounded preceding AND current row) AS cumulative_rev
    FROM {{ref('agg_unit_pnl_monthly')}}) me
  LEFT JOIN {{source('utils', 'temp_montreal_adj_rent')}} t1 ON me.unit_id = t1.unit_id
  WHERE COALESCE(cumulative_rev, 0) <> 0
   ),
raw_derived_me_adj AS (
  SELECT 
     me.unit_id,
     me.month_date,
     coalesce(ramp.ramp_index/100,1) AS ramp_index_calc,
     (me.non_lease_total / ramp_index_calc) AS dr_monthly_rev,
     coalesce(si.seasonality_index/100,1) AS seasonality_index_calc,
     (me.non_lease_total / seasonality_index_calc) AS sa_rev,
     (coalesce(me.non_lease_total / ramp_index_calc / seasonality_index_calc,0)) + COALESCE(lease_total,0) AS dr_ds_monthly_rev,   
     (AVG(CASE WHEN dr_ds_monthly_rev > 0 THEN dr_ds_monthly_rev ELSE 0 END) OVER (partition by me.unit_id ORDER BY me.months_live, unit_id ROWS BETWEEN 11 PRECEDING AND CURRENT ROW) * 12) AS annualized_revenue,
     (AVG(CASE WHEN me.rent_tax_adj <= -500 THEN me.rent_tax_adj END) OVER (partition by me.unit_id ORDER BY me.months_live ROWS BETWEEN 11 PRECEDING AND CURRENT ROW) * 12) as historical_rent,
     (AVG(CASE WHEN me.rent_tax_adj <= -500 THEN me.rent_tax_adj END) OVER (partition by me.unit_id ORDER BY me.months_live ROWS BETWEEN CURRENT ROW AND 11 following) * 12) as ntm_rent,
     CASE 
          WHEN ((COALESCE(me.rent_tax_adj,0) = 0 OR me.months_live <= 3) AND ntm_rent <> 0) THEN ntm_rent 
          ELSE historical_rent END AS annualized_rent,
      (nvl(annualized_revenue,0) + nvl(annualized_rent,0)) as annualized_gross_profit, --rent is -ve
      (AVG(CASE WHEN COALESCE(sa_rev,0) + COALESCE(lease_total,0) > 0 THEN COALESCE(sa_rev,0) + COALESCE(lease_total,0) END) OVER (partition by me.unit_id ORDER BY me.months_live, unit_id ROWS BETWEEN 11 PRECEDING AND CURRENT ROW) * 12) AS annualized_revenue_ds,
      (AVG(CASE WHEN COALESCE(dr_monthly_rev,0) + COALESCE(lease_total,0) > 0 THEN COALESCE(dr_monthly_rev,0) + COALESCE(lease_total,0) END) OVER (partition by me.unit_id ORDER BY me.months_live, unit_id ROWS BETWEEN 11 PRECEDING AND CURRENT ROW) * 12) AS annualized_revenue_dr,
      (AVG(CASE WHEN total_rev > 0 THEN total_rev END) OVER (partition by me.unit_id ORDER BY me.months_live, unit_id ROWS BETWEEN 11 PRECEDING AND CURRENT ROW) * 12) AS annualized_revenue_nr_ns,
      (AVG(me.rent_tax_adj) OVER (partition by me.unit_id ORDER BY me.months_live ROWS BETWEEN 11 PRECEDING AND CURRENT ROW) * 12) as historical_rent_na
  FROM  raw_derived_me  me
  JOIN {{ref('dim_unit')}} u on me.unit_id=u.id
  LEFT JOIN {{source('utils', 'fact_ramp_index')}} ramp ON me.adj_months_live = ramp.months_live and me.building_size between ramp.property_size_min and ramp.property_size_max
  LEFT JOIN {{source('utils', 'fact_seasonality_index')}} si ON u.city = si.city AND u.bedroom_count = si.br_count AND EXTRACT(month from me.month_date) = si.month
WHERE me.months_live > 0
  --and month_date < LEAST(CURRENT_DATE,approx_dead_date)
  ORDER BY me.unit_id ASC, me.month_date ASC
)
SELECT 
    me.unit_id,
    me.building_id,
    me.month_date,
    me.building_size,
    me.total_sonder_rev,
    me.total_rev,
    me.total_discounts,
    me.non_lease_total,
    me.lease_total,
    --me.rent,
    me.expected_rent_pam_amount as rent,
    me.cohort,
    me.months_live,
    me.adj_months_live,
    annualized_revenue,
    annualized_rent,
    annualized_gross_profit,
    ramp_index_calc as ramp_index,
    dr_monthly_rev,
    seasonality_index_calc as seasonality_index,
    sa_rev,
    dr_ds_monthly_rev,   
    historical_rent,
    ntm_rent,
    annualized_revenue_ds,
    annualized_revenue_dr,
    annualized_revenue_nr_ns,
    historical_rent_na
FROM raw_derived_me  me
LEFT JOIN raw_derived_me_adj me_adj ON me.unit_id = me_adj.unit_id AND me_adj.month_date = me.month_date
WHERE me.months_live > 0