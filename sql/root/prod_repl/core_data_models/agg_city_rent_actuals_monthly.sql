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
       ,r.bill_date
       ,r.expense_recognition_period
       ,r.expense_recognition_date
       ,sum(r.actual_amount) AS actual_amount
       ,sum(r.actual_amount_local) AS actual_amount_local
       ,sum(r.expected_amount) AS expected_amount
       ,sum(r.expected_amount_local) AS expected_amount_local
       ,sum(r.gaap_amount) AS gaap_amount
       ,sum(r.gaap_amount_local) AS gaap_amount_local
FROM {{ref('fact_rent_actuals')}} r
GROUP BY 1,2,3,4,5,6,7,8,9,10,11