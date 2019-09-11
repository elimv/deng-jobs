WITH latest AS (
	SELECT city
	, month_date
	, MAX(report_date) as report_date
  FROM {{ source('prod_repl_dashboards', 'booked_rev_forecast_inputs') }}
	GROUP BY 1,2
	)

, calcs AS (SELECT fi.month_date
	, fi.city
	, a.takeover_units
	, a.live_units AS live_units

	, a.total_available_days AS tot_available_days
	, a.st_available_days AS str_available_days
	, a.lt_available_days as ltr_available_days
	, str_available_days * fi.forecasted_end_occ AS str_booked_days
	, a.lt_booked_days as ltr_booked_days
	, a.total_internal_holds as total_internal_holds

	, str_net + (str_available_days * (fi.forecasted_end_occ - a.str_or) * fi.forecasted_remaining_adr) AS st_net
	, (a.str_total / a.str_net) * st_net AS st_total
	, a.str_cancelled AS st_cancelled
	, a.ltr as ltr

	, (a.channel_commission / a.str_net) * st_net AS channel_commission
	, fi.forecasted_end_occ AS str_or
	, st_total / str_available_days AS st_total_revpar
	, st_net / str_available_days AS st_net_revpar
	, CASE WHEN str_booked_days = 0 THEN 0 ELSE st_total / str_booked_days END AS st_total_adr
	, CASE WHEN str_booked_days = 0 THEN 0 ELSE st_net / str_booked_days END AS st_net_adr

	FROM {{ ref('booked_rev_actuals') }} a
	LEFT JOIN {{ source('prod_repl_dashboards', 'booked_rev_forecast_inputs') }} fi ON fi.month_date = a.month_date
		AND fi.city = a.city
	LEFT JOIN latest ON latest.city = fi.city
		AND latest.month_date = fi.month_date
	--filtering to most recent report date
	WHERE fi.report_date = latest.report_date
)

SELECT month_date
, city
, st_total + ltr AS total_rev
, st_total AS str_total
, st_net AS str_net
, st_cancelled AS str_cancelled
, ltr AS ltr
, NULL AS cc_fees
, channel_commission AS channel_commission
, NULL AS str_cleaning
, tot_available_days AS total_available_days
, str_available_days AS st_available_days
, ltr_available_days AS lt_available_days
, str_booked_days + ltr_booked_days AS total_booked_days
, str_booked_days AS st_booked_days
, ltr_booked_days AS lt_booked_days
, NULL AS checkouts
, takeover_units
, live_units
, st_net_revpar AS str_net_revpar
, st_total_revpar AS str_total_revpar
, NULL AS blended_revpar
, st_net_adr AS str_net_adr
, st_total_adr AS str_total_adr
, NULL AS blended_adr
, str_or
, NULL AS blended_or
, total_internal_holds
FROM calcs
