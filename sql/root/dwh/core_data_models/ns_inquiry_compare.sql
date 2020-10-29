{{
    config(
        materialized='view',
        schema = "staging"
    )
}}

select abs(sum(ns_total-ben_total)/sum(ns_total))
-- , abs(sum(ns_total) - sum(ben_total)), sum(ns_total)
from
"CORE_DATA_MODELS"."REVENUE_COMPARISON"
where booked_at >= current_timestamp - interval '1 week'
and booked_at < current_timestamp - interval '24 hours' -- Buffer for data to sync to Snowflake
-- where date_trunc('month',booked_at) = date_trunc('month',current_date())
                                       
