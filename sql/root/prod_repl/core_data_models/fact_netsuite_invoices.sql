{{config(materialized="table",schema = "staging")}}

SELECT
    try_to_numeric(coalesce(t.ben_inquiry_number, t.sonder_id)) as inquiry_id,
    tl.start_date_line::date as checkin_dt,
    tl.end_date_line::date as checkout_dt,
    case
        when trim(tl.memo) = 'Base Fee' then 1
        when trim(tl.memo) = 'Cleaning Fee' then 2
        when trim(tl.memo) = 'Channel Commission' then 3
        when trim(tl.memo) in ('Taxes', 'Tax', 'VAT', 'GST', 'PST') then 4
        when trim(tl.memo) = 'Other Fee' then 5
        when trim(tl.memo) = 'Transaction Fee' then 6
        when trim(tl.memo) = 'Additional Cleaning' then 7
        when trim(tl.memo) = 'Parking' then 8
        when trim(tl.memo) = 'Towels' then 9
        when trim(tl.memo) = 'Shipping' then 10
        when trim(tl.memo) = 'Lost Keys' then 11
        when trim(tl.memo) = 'Guest Request' then 12
        when trim(tl.memo) = 'Furniture or Fixture Damage' then 13
        when trim(tl.memo) = 'Unit Damage' then 14
        when trim(tl.memo) = 'Building Damage' then 15
        when trim(tl.memo) = 'Theft' then 16
        when trim(tl.memo) = 'Fixed Discount' then 35
        when trim(tl.memo) = 'Percentage Discount' then 36
        else 17 end as ben_item_id,
    lower(trim(tl.memo)) as memo,
    sum(-1*tl.amount_foreign) as ns_total,
    cur.symbol as currency_code,
    tl.date_created::date as create_dt,
    tl.date_last_modified_gmt::date as update_dt
FROM {{source('netsuite','transactions')}} t
JOIN {{source('netsuite','transaction_lines')}} tl ON t.transaction_id = tl.transaction_id
LEFT JOIN {{source('netsuite','currencies')}} cur ON cur.currency_id = t.currency_id
WHERE t.transaction_type in ('Credit Memo', 'Invoice')
  and tl.item_id is not null
  and inquiry_id is not null
GROUP BY 1,2,3,4,5,7,8,9
