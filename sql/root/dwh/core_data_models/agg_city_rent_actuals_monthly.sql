{{
    config(
        materialized="table",
        schema = "staging"
    )
}}


SELECT r.city
       ,r.account_number
       ,r.account_description
       ,r.transaction_type
       ,r.status
       ,r.currency
       ,r.unit_type
       ,r.bill_period
       ,r.expense_recognition_period
       ,sum(r.actual_amount) AS actual_amount
       ,sum(r.actual_amount_local) AS actual_amount_local
FROM {{ref('fact_rent_actuals')}} r
WHERE transaction_type in ('Bill', 'Bill Credit')
GROUP BY 1,2,3,4,5,6,7,8,9