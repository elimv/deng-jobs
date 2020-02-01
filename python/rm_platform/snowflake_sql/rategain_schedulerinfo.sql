select
	schedulerid,
	schedulername,
	requestgenerationday,
	requestgenerationtime,
	weekofyear,
	currency,
	isactive,
	createdon::timestamp_ntz as createdon,
	createdby,
	modifiedon::timestamp_ntz as modifiedon,
	modifiedby,
	purpose
from dwh.rategain.schedulerinfo