INSERT INTO airdna_monitoring.daily_calendars_property_counts (city, property_count, report_date)
SELECT
       CASE
           WHEN dp.city IS NULL THEN dp.state
           WHEN dp.state = 'Hawaii'
                AND dp.city <> 'Honolulu' THEN dp.state
           ELSE dp.city
       END AS city,
       count(dc.property_id) property_count,
       dc.report_date
FROM dwh.airdna.daily_calendars_new dc
JOIN dwh.airdna.daily_properties_new_latest dp ON dc.property_id = dp.property_id
WHERE dc.report_date = DATEADD(day, -1, CURRENT_DATE)
GROUP BY 1,
         3
ORDER BY 1
