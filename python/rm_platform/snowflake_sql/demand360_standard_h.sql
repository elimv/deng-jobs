select
	subscriber_prop_id,
	comp_set_id,
	currency_code,
	as_of_date,
	stay_date,
	source_detail_code,
	market_segment_detail_code,
	nvl(hotel_arrivals,0) as hotel_arrivals,
	nvl(hotel_nights_arriving,0) as hotel_nights_arriving,
	nvl(hotel_room_nights,0) as hotel_room_nights,
	nvl(hotel_revenue,0) as hotel_revenue,
	nvl(market_arrivals,0) as market_arrivals,
	nvl(market_nights_arriving,0) as market_nights_arriving,
	nvl(market_room_nights,0) as market_room_nights,
	nvl(market_revenue,0) as market_revenue,
	nvl(hotel_lead_time_same_day,0) as hotel_lead_time_same_day,
	nvl(hotel_lead_time_1_3_days,0) as hotel_lead_time_1_3_days,
	nvl(hotel_lead_time_4_7_days,0) as hotel_lead_time_4_7_days,
	nvl(hotel_lead_time_8_14_days,0) as hotel_lead_time_8_14_days,
	nvl(hotel_lead_time_15_30_days,0) as hotel_lead_time_15_30_days,
	nvl(hotel_lead_time_31_days,0) as hotel_lead_time_31_days,
	nvl(market_lead_time_same_day,0) as market_lead_time_same_day,
	nvl(market_lead_time_1_3_days,0) as market_lead_time_1_3_days,
	nvl(market_lead_time_4_7_days,0) as market_lead_time_4_7_days,
	nvl(market_lead_time_8_14_days,0) as market_lead_time_8_14_days,
	nvl(market_lead_time_15_30_days,0) as market_lead_time_15_30_days,
	nvl(market_lead_time_31_days,0) as market_lead_time_31_days,
	file_ref_datetime_str,
	dw_load_date
from {{ dwh_db }}.demand360.standard_h
where 1=1
and dw_load_date = (select max(dw_load_date) from {{ dwh_db }}.demand360.standard_h)


