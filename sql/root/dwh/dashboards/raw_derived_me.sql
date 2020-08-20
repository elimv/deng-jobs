WITH monthly_economics AS (
 SELECT
  	mu.unit_id
  	, mu.month_date
  	, COALESCE(mu.total_rev,0) as total_rev
  	, COALESCE(mu.total_rev,0) - COALESCE(mu.ltr,0) as str
  	, COALESCE(mu.ltr,0) as ltr
  	, COALESCE(mu.rent,0) as rent
  	-- , CASE WHEN mu.unit_id = t1.unit_id THEN (rent*0.8525) ELSE mu.rent END AS rent_tax_adj
  	, (-rs.monthly_rent / COALESCE(ce.rate,1)) AS rent_adjusted
  	, CASE WHEN mu.unit_id = t1.unit_id THEN (rent_adjusted*0.8525) ELSE rent_adjusted END AS rent_tax_adj
  	, sum(total_rev) over (partition by mu.unit_id ORDER BY month_date rows BETWEEN unbounded preceding AND current row) AS cumulative_rev
  	, sum(total_rev) over (partition by mu.unit_id ORDER BY month_date rows BETWEEN unbounded preceding AND current row) > 0 AS has_earned_revenue
  	, NULL as count_bookings
  	, mu.implied_units
  	, NULL as is_mature
 FROM dashboards.monthly_unit_economics mu
  	LEFT JOIN dashboards.units_derived u ON mu.unit_id = u.id
  	LEFT JOIN dashboards.rent_schedule_monthly rs ON mu.month_date = rs.date AND mu.unit_id = rs.unit_id
  	LEFT JOIN dashboards.currency_exchange_monthly ce ON u.currency = ce.base AND ce.target = 'USD'
        AND ce.dt = (CASE WHEN mu.month_date <= date_trunc('month',current_date) THEN mu.month_date ELSE date_trunc('month',current_date) END)
  	LEFT JOIN utils.temp_montreal_adj_rent t1 ON mu.unit_id = t1.unit_id
 -- WHERE u.source = 'leasing'
 --  	AND month_date < LEAST(CURRENT_DATE, u.approx_dead_date)
 ORDER BY unit_id, month_date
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
COALESCE(cumulative_rev, 0) > 0
ORDER BY 1,3