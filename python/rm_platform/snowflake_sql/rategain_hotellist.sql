select
	hotelid,
	cityid,
	hotelname,
	address,
	city,
	state,
	country,
	nvl(latitude,0) as latitude,
	nvl(longitude,0) as longitude,
	propertytype,
	nvl(starrating,0) as starrating,
	isactive,
	nvl(createdon,to_timestamp(to_date('1999-12-31')))::timestamp_ntz as createdon,
	createdby,
	nvl(modifiedon,to_timestamp(to_date('1999-12-31')))::timestamp_ntz as modifiedon,
	modifiedby
from dwh.rategain.hotellist