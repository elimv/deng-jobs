 {{
    config(
        materialized="table",
        schema = "staging"
    )
}}

SELECT 
 u.city_id
,u.city
,agg.month_date
,sum(agg.total_sonder_rev) as total_sonder_rev
,sum(agg.total_rev) as total_rev
,sum(agg.total_discounts) as total_discounts
,sum(agg.non_lease_total) as non_lease_total
,sum(agg.lease_total) as lease_total
,sum(agg.expected_rent_pam_amount) as expected_rent_pam_amount
,sum(agg.expected_rent_ns_amount) as expected_rent_ns_amount
,sum(agg.actual_rent_ns_amount) as actual_rent_ns_amount


FROM {{ref('agg_unit_pnl_monthly')}} agg
 LEFT JOIN {{ref('dim_unit')}} u on agg.unit_id = u.id
GROUP BY 1,2,3 

