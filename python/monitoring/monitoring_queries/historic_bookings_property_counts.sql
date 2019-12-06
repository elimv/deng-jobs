INSERT INTO airdna_monitoring.historic_bookings_property_count (city, property_count, report_date)
SELECT
       CASE
           WHEN ep.state IS NULL AND ep.city IS NULL then 'Not Found'
           WHEN ep.city IS NULL and ep.state is not null THEN ep.state
           WHEN ep.state = 'Hawaii'
                AND ep.city <> 'Honolulu' THEN ep.state
           ELSE ep.city
       END AS city,
       count(hb.property_id) property_count,
       hb.report_date
FROM dwh.airdna.historic_bookings hb
JOIN dwh.airdna.extended_properties_latest ep ON hb.property_id = ep.property_id
WHERE hb.report_date >= date_trunc('MONTH', CURRENT_DATE)
GROUP BY 1,
         3
ORDER BY 1
