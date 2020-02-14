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
from dwh.demand360.standard
where 1=1
--and file_ref_datetime_str in ('20200128_170000','20200124_170000','20200121_170000','20200117_170000','20200114_170000','20200110_170000','20200107_170000','20200103_170000','20191231_170000','20191227_170000','20191224_170000','20191220_170001','20191217_170000','20191213_170000','20191210_170000','20191206_170000','20191203_170000','20191129_170000','20191126_170003','20191122_170000','20191119_170001','20191115_170000','20191112_170000','20191108_170000','20191105_170000')
--and file_ref_datetime_str in ('20191101_170000','20191029_170000','20191025_170000','20191024_000000','20191022_170003','20191017_000000','20191010_000000','20191003_000000','20190926_000000','20190919_000000','20190912_000000','20190905_000000','20190829_000000','20190822_000000','20190815_000000','20190808_000000','20190801_000000','20190725_000000','20190718_000000','20190711_000000','20190704_000000','20190627_000000','20190620_000000','20190613_000000','20190606_000000')
--and file_ref_datetime_str in ('20190530_000000','20190523_000000','20190516_000000','20190509_000000','20190502_000000','20190425_000000','20190418_000000','20190411_000000','20190404_000000','20190328_000000','20190321_000000','20190314_000000','20190307_000000','20190228_000000','20190221_000000','20190214_000000','20190207_000000','20190131_000000','20190124_000000','20190117_000000','20190110_000000','20190103_000000','20181227_000000','20181220_000000','20181213_000000')
--and file_ref_datetime_str in ('20181206_000000','20181129_000000','20181122_000000','20181115_000000','20181108_000000','20181101_000000','20200131_170000','20200204_170000')
and dw_load_date = (select max(dw_load_date) from dwh.demand360.standard)
