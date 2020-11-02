SELECT
    id,
    inquiry_id,
    los_multiplier_id,
    los_multiplier_value,
    created_at,
    updated_at
FROM {{ prod_repl_db }}.flatbook_public.rmp_rate_metadata
WHERE _FIVETRAN_DELETED=FALSE
