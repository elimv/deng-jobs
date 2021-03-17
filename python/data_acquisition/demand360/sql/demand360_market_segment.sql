select
	segment_code,
	market_segment_group,
	market_segment,
	market_segment_detail,
	dw_load_date
from {{ dwh_db }}.demand360.market_segment
where dw_load_date = (select max(dw_load_date) from {{ dwh_db }}.demand360.market_segment)
