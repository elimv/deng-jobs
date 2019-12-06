INSERT INTO airdna_monitoring.daily_properties_property_counts (city, property_count, report_date)
SELECT
       CASE
           WHEN city IS NULL THEN state
           WHEN state = 'Hawaii'
                AND city <> 'Honolulu' THEN state
           ELSE city
       END AS city,
       count(property_id) property_count,
       report_date
FROM dwh.airdna.daily_properties_new
WHERE report_date = DATEADD(day, -1, CURRENT_DATE)
GROUP BY 1,
         3
ORDER BY 1
