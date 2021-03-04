SELECT
    id,
    date,
    base,
    target,
    nvl(rate,-1) as rate
FROM {{ prod_repl_db }}.flatbook.currency_exchange_rates
WHERE _FIVETRAN_DELETED=FALSE
    and date = (select max(date) from {{ prod_repl_db }}.flatbook.currency_exchange_rates)
    and base is not null
    and target is not null
