{{
    config(
        materialized="incremental",
        incremental_strategy='delete+insert',
        unique_key='as_at_date'
    )
}}


WITH get_month_dates AS (
SELECT DISTINCT d.month_end_date as snapshot_date
  FROM prod_repl.core_data_models.dim_date d
WHERE DATE_TRUNC('month',d.date) = DATEADD('month', -1, DATE_TRUNC('month',current_date()))
)


, pipedrive_deals AS

(
select distinct
  to_date(date_trunc('month', deals.close_time)) as signed_month
, to_date(deals.close_time) as signed_date_pipedrive
, cast(deals.deal_id as varchar) as deal_id
, deals.title
, deals.status
, deals.city
, CASE WHEN deals.PROPERTY_TYPE = 'hotel' THEN 'hotel' ELSE 'MF' END as MF_Hotel
, deals.NUM_units_deal as num_of_units_in_deal
, to_date(deals.LEASE_COMMENCEMENT_DATE) as LEASE_COMMENCEMENT_DATE
, to_date(deals.WON_TIME) as WON_DATE
, dates.snapshot_date as as_at_date
from prod_repl.core_data_models.dim_deal deals
join get_month_dates dates on to_date(deals.close_time) <= dates.snapshot_date
where status ilike 'won'
)

--select * from pipedrive_deals;


, cuf_deals AS
(
select distinct to_date(date_trunc('month', CUF.SIGN_DATE)) as signed_month
, to_date(CUF.SIGN_DATE) as signed_date_cuf
, cast(CUF.deal_id as varchar) as deal_id
, dates.snapshot_date as as_at_date
from
 prod_repl.cdm_snapshots.dim_unit_snapshots AS CUF
join get_month_dates AS dates on cuf.snapshot_date = dates.snapshot_date
)




select COALESCE(pipedrive.as_at_date,cuf.as_at_date) as as_at_date
, COALESCE(pipedrive.signed_month,cuf.signed_month) as signed_month
,pipedrive.signed_date_pipedrive
,cuf.signed_date_cuf
,COALESCE(pipedrive.deal_id,cuf.deal_id) as deal_id
,CASE WHEN (pipedrive.deal_id IS NOT NULL AND cuf.deal_id IS NOT NULL)
      THEN 'Both'
      WHEN (pipedrive.deal_id IS NOT NULL AND cuf.deal_id IS NULL)
      THEN 'Pipedrive'
      WHEN (cuf.deal_id IS NOT NULL AND pipedrive.deal_id IS NULL)
      THEN 'CUF'
      END AS system
, pipedrive.title
, pipedrive.status
, pipedrive.city
, pipedrive.MF_Hotel as PRODUCT
, pipedrive.num_of_units_in_deal as num_of_units_in_deal
, pipedrive.LEASE_COMMENCEMENT_DATE
, pipedrive.WON_DATE
FROM pipedrive_deals as pipedrive
FULL OUTER JOIN cuf_deals cuf ON pipedrive.deal_id = cuf.deal_id
