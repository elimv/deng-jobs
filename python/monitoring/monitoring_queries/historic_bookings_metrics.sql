INSERT INTO airdna_monitoring.historic_bookings_metrics (target_date_count, min_DBA, max_DBA, report_date)
SELECT count(DISTINCT target_date) AS target_date_count,
       min(datediff(DAY, booked_date, target_date)) AS min_DBA,
       max(datediff(DAY, booked_date, target_date)) AS max_DBA,
       date_trunc('MONTH', CURRENT_DATE) as report_date
FROM dwh.airdna.historic_bookings
WHERE report_date >= date_trunc('MONTH', CURRENT_DATE)
GROUP BY 4
