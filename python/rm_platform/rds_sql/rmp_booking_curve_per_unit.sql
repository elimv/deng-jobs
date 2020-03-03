with dba as
(
select
    dba,
    'TEXT_VAL' as JOIN_COL
from utils.dba_serie_180
),

bc_inquiries as
(
select
    unit_id,
    neighborhood,
    neighborhood_id,
    city,
    city_id,
    br_count,
    days_before_start,
    days_before_end,
    'TEXT_VAL' as JOIN_COL
from rm_platform.booking_curve_inquiries
)

select
    b.unit_id,
    b.neighborhood,
    b.neighborhood_id,
    b.city,
    b.city_id,
    b.br_count,
    d.dba,
    sum(greatest(b.days_before_end - greatest(b.days_before_start, d.dba), 0)) as booking_counter
from bc_inquiries b
inner join dba d on b.JOIN_COL = d.JOIN_COL
where b.days_before_end > d.dba
group by
    b.unit_id,
    b.neighborhood,
    b.neighborhood_id,
    b.city,
    b.city_id,
    b.br_count,
    d.dba

