 {{
    config(
        materialized="view",
        schema = "staging"
    )
}}

select 
unit_id,
building_id,
month_date,
building_size,
total_sonder_rev,
total_rev,
total_discounts,
non_lease_total,
lease_total,
rent,
cohort,
months_live,
adj_months_live,
annualized_revenue,
annualized_rent,
annualized_gross_profit
from {{ref('agg_unit_economics_model')}}