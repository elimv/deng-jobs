{{
    config(
        materialized='table'
    )
}}



select
    property_id,
    start_date,
    end_date,
    capacity,
    file_ref_datetime_str,
    dw_load_date
from
(
select
 property_id,
 start_date,
 end_date,
 capacity,
 file_ref_datetime_str,
 dw_load_date,
 row_number() over (partition by property_id,start_date,end_date,capacity,file_ref_datetime_str,dw_load_date order by dw_load_date desc) as rn
from
(
select
    property_id,
    case when left(to_char(start_date),2) = '00' then to_date('20'||right(to_char(start_date),8))
                                                 else to_date(to_char(start_date)) end as start_date,
    case when left(to_char(end_date),2) = '00' then to_date('20'||right(to_char(end_date),8))
                                                else to_date(to_char(end_date)) end as end_date,
    capacity,
    file_ref_datetime_str,
    dw_load_date
from {{source('demand360', 'capacity')}}
) )
where rn =1