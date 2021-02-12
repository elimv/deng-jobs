SELECT
    city_id,
    city,
    building_id,
    building_ref,
    nvl(bedroom_count,0) as bedroom_count,
    nvl(dba_lower,0) as dba_lower,
    nvl(dba_upper,0) as dba_upper,
    nvl(price_min,0) as price_min,
    nvl(price_max,0) as price_max
FROM {{ rmp_db }}.rm_platform.price_guardrails
WHERE 1=1
    and city_id is not null
    and city is not null
    and building_id is not null
    and building_ref is not null
