insert into prod_repl.dashboards.price_histories (
select
  distinct date_pricing_id
  , price_dt
  , unit_id
  , price
  , cast(recorded_at as TIMESTAMP_NTZ(9)) as recorded_at
  , case
      when "TYPE"=1 then 'inquiries'
      when "TYPE"=2 then 'lease_inquiries'
      when "TYPE"=3 then 'internal_holds'
    end as "BLOCK_TYPE"
  , "OBJECT_ID"
  , case
      when life_status = 1 then 'signed'
      when life_status = 2 then 'on_boarding'
      when life_status = 3 then 'complete'
      when life_status = 4 then 'dead'
    end as "LIFE_STATUS"
    , cast(recorded_at as date) as recorded_date
  FROM prod_repl.pricing_backup_public.price_histories
  where cast(recorded_at as date) = to_date('{YYYYMMDD}', 'YYYYMMDD')
)
