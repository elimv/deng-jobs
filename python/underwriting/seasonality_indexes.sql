SELECT
    city
    , br_count
    , month
    , seasonality_index
FROM
    prod_repl.dragonfly_underwriting.seasonality_indices

WHERE
_fivetran_deleted = False