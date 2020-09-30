select
    snapshot_date,
    city,
    city_id,
    property_size,
    num_units,
    score,
    timestamp,
    bp_version,
    to_version,
    hs_version
from {{ rmp_db }}.rm_platform.health_score_latest

-- TO-DO: pre-covid junk values; logic update YM/DS 
union

select 
    snapshot_date,
    city,
    city_id,
    property_size,
    num_units,
    score,
    timestamp,
    bp_version,
    to_version,
    hs_version
from {{ rmp_db }}.rm_platform.health_score_palm_springs
