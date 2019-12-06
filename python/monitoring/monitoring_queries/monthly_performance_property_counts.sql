INSERT INTO airdna_monitoring.monthly_performance_property_counts (city, property_count, report_date)
SELECT
       CASE
           WHEN city IS NULL THEN state
           WHEN state = 'Hawaii'
                AND city <> 'Honolulu' THEN state
           ELSE city
       END AS city,
       count(property_id) property_count,
       report_date
FROM airdna.monthly_performance
WHERE report_date >= date_trunc('MONTH', CURRENT_DATE)
GROUP BY 1,
         3
ORDER BY 1
