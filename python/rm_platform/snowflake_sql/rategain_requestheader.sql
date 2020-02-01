select
	requestid,
	requesttitle,
	requesttype,
	schedulerid,
	currency,
	status,
	nvl(requestcount,0) as requestcount,
	nvl(processedrequest,0) as processedrequest,
	nvl(failedrequest,0) as failedrequest,
	nvl(pendingrequest,0) as pendingrequest,
	nvl(availableresponse,0) as availableresponse,
	nvl(closedresponse,0) as closedresponse,
	nvl(createdon,to_timestamp(to_date('1999-12-31')))::timestamp_ntz as createdon,
	createdby,
	nvl(modifiedon,to_timestamp(to_date('1999-12-31')))::timestamp_ntz as modifiedon,
	modifiedby
from dwh.rategain.requestheader