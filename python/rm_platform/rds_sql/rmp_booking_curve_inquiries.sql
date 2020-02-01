select
    i.unit_id,
    pub.neighborhood,
    pro.neighborhood_id,
    pub.city,
    pro.city_id,
    pub.br_count,
    i.id as inquiries_id,
    date_part('day',check_in_dt - booked_at) as days_before_start,
    date_part('day',check_out_dt - booked_at) as days_before_end
from flatbook.inquiries i
inner join flatbook.units_derived pub on pub.id=i.unit_id
inner join rm_platform.active_units au on au.unit_id = i.unit_id
inner join flatbook.units pro on pro.id = pub.id
where i.load_timestamp = (select max(load_timestamp) from flatbook.inquiries i2) and
	pub.load_timestamp = (select max(load_timestamp) from flatbook.units_derived ud) and
	au.load_timestamp  = (select max(load_timestamp) from rm_platform.active_units au1) and
	pro.load_timestamp = (select max(load_timestamp) from flatbook.units pro1) and
	i.check_in_dt >= '2017-01-01' and
    i.state='booked' and
    (i.type is null or i.type = '')