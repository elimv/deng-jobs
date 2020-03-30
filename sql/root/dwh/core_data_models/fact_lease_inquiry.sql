  {{
    config(
        materialized='incremental',
        unique_key='primary_key'
    )
}}

select distinct
concat(ml.master_lease_id,'-',bs.bill_date) as primary_key
,ml.master_lease_id as netsuite_id 
,case when len(master_lease_name)>4 then substr(regexp_substr(master_lease_name,'/.*$'),3,4)
      else master_lease_name end as flex_lease_id 
,ml.master_lease_name
,ml.lease_signing_date
,ml.lease_start_date
,ml.lease_end_date
,ml.prorate_first_month
,ml.prorate_last_month
,e.sonder_unit_id
,bs.bill_net_amount
,bs.bill_net_amount_foreign
,bs.bill_date
,ml.last_modified_date
from "PROD_REPL"."NETSUITE_PUBLIC"."MASTER_LEASE" ml
join "PROD_REPL"."NETSUITE_PUBLIC"."ENTITY" e on ml.unit_id = e.entity_id
join "PROD_REPL"."NETSUITE_PUBLIC"."TRANSACTIONS" t on ml.master_lease_id = t.master_lease_id and t.transaction_type = 'Sales Order'
join "PROD_REPL"."NETSUITE_PUBLIC"."BILLING_SCHEDULE" bs on t.transaction_id = bs.transaction_id
where bs._fivetran_deleted = FALSE
and bs.transaction_line_id <>0

{% if is_incremental() %}
  and ml.last_modified_date::timestamp_ntz > (select dateadd('day',-1,max(ml.last_modified_date::timestamp_ntz)) from {{ this }} ) 
{% endif %}