INSERT INTO airdna_monitoring.daily_calendars_metrics (target_date_count, min_DBA, max_DBA, report_date)
SELECT count(DISTINCT target_date) AS target_date_count,
       min(datediff(DAY, booked_date, target_date)) AS min_DBA,
       max(datediff(DAY, booked_date, target_date)) AS max_DBA,
       report_date
FROM dwh.airdna.daily_calendars_new
WHERE report_date = DATEADD(DAY, -1, CURRENT_DATE)
GROUP BY 4
