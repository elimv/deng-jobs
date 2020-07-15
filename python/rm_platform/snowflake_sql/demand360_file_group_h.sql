select
	subscriber_prop_id,
	comp_set_id,
	as_of_date,
	stay_date,
	hotel_group_blk_comm,
	hotel_group_room_nights,
	market_group_blk_comm,
	market_group_room_nights,
	hotel_unsold_block,
	market_unsold_block,
	file_ref_datetime_str,
	dw_load_date
from {{ dwh_db }}.demand360.file_group_h
where dw_load_date = (select max(dw_load_date) from {{ dwh_db }}.demand360.file_group_h)


