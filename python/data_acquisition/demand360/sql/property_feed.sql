with building_units as (
    select
      u.building_id,
      min(u.availability_start_dt) as first_open,
      count(distinct u.id) as units
    from "PROD_REPL"."FLATBOOK_PUBLIC"."UNITS" u
    where
       u.bookable_at is not null
    group by 1)
select
    'X' as action,
    to_varchar(CURRENT_TIMESTAMP, 'YYYY-MM-DD HH:MI:SS') as extract_dttm,
    date_trunc('day',current_date)::DATE as extract_asof_dt,
    'SD' as data_prov_cd,
    'SD' as hotel_chain_cd,
    b.id as prop_cd,
    b.street_address || ', ' || c.name as prop_nm,
    b.address as addr,
    c.name as addr_city,
    (case when b.country in ('United States','Canada') then b.state_code else null end) as addr_state_cd,
    b.postal_code as addr_postal,
    b.country_code as addr_country_cd,
    c.abbreviation as city_cd,
    '' as prop_phone_tel_num,
    date_trunc('day',u.first_open)::date as prop_dt_open,
    '' as prop_dt_closed,
    u.units as prop_num_rooms,
    'O' as property_status,
    'C' as property_type,
    'C' as management_type,
    'C' as ownership_type,
    'Y' as group_dta_ind,
    b.longitude,
    b.latitude
from "PROD_REPL"."FLATBOOK_PUBLIC"."BUILDINGS" b
    join "PROD_REPL"."FLATBOOK_PUBLIC"."CITIES" c on b.city_id = c.id
    join building_units u on b.id = u.building_id