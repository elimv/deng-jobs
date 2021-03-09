create table rm_platform.active_units
(
    unit_id	numeric(38,0),
    neighborhood	text,
    neighborhood_id	numeric(38,0),
    city	text,
    city_id	numeric(38,0),
    building_id	numeric(38,0),
    br_count	numeric(38,0),
    internal_ref	text,
    address	text,
    location_id	text
);

create table rm_platform.airdna_cities
(
    sonder_city_id	numeric(38,0),
    airdna_city_name	text,
    lat	numeric(38,2),
    lng	numeric(38,2),
    regional_manager_id	numeric(38,0),
    backup_regional_manager_id	numeric(38,0),
    country	text,
    currency	text,
    timezone	text,
    concierge_responsible_id	numeric(38,0),
    description	text,
    getting_around	text,
    playlist	text,
    abbreviation	text,
    inquiry_email	text,
    crib_available	numeric(38,0),
    air_mattresses	numeric(38,0),
    vat	numeric(38,2),
    additional_tax	numeric(38,2),
    master_door_code	text,
    effective_tax	numeric(38,2),
    asana_ops_project_id	text,
    utilities_drive_folder	text,
    hours_notice_to_book	numeric(38,0),
    is_test	bool,
    slack_channel_name	text
);

create table rm_platform.booking_curve_inquiries
(
    unit_id	numeric(38,0),
    neighborhood	text,
    neighborhood_id	numeric(38,0),
    city	text,
    city_id	numeric(38,0),
    br_count	numeric(38,0),
    inquiries_id	numeric(38,0),
    days_before_start	numeric(38,0),
    days_before_end	numeric(38,0)
);

create table rm_platform.booking_curve_per_unit
(
    unit_id	numeric(38,0),
    neighborhood	text,
    neighborhood_id	numeric(38,0),
    city	text,
    city_id	numeric(38,0),
    br_count	numeric(38,0),
    dba	numeric(38,0),
    booking_counter	numeric(38,0)
);

create table rm_platform.aggregated_booking_curve
(
    neighborhood	text,
    neighborhood_id	numeric(38,0),
    city	text,
    city_id	numeric(38,0),
    br_count	numeric(38,0),
    dba	numeric(38,0),
    booking_count	numeric(38,0),
    unit_count	numeric(38,0),
    unit_list	text
);

create table rm_platform.occupancy_snapshots
(
    target_date	date,
    unit_id	numeric(38,0),
    building_id	numeric(38,0),
    neighborhood	text,
    neighborhood_id	numeric(38,0),
    city	text,
    city_id	numeric(38,0),
    br_count	numeric(38,0),
    internal_ref	text,
    inquiries_id	numeric(38,0),
    internal_holds_id	numeric(38,0),
    lease_inquiries_id	numeric(38,0),
    internal_inquiry	int,
    day_available	int,
    day_booked	int,
    snapshot_date	date
);

create table rm_platform.unit_occupancy_calendar
(
    target_date	date,
    dba	numeric(38,0),
    unit_id	numeric(38,0),
    building_id	numeric(38,0),
    neighborhood	text,
    neighborhood_id	numeric(38,0),
    city	text,
    city_id	numeric(38,0),
    br_count	numeric(38,0),
    internal_ref	text,
    occupancy_t_0	numeric(38,0),
    availability_t_0	numeric(38,0),
    occupancy_t_1	numeric(38,0),
    availability_t_1	numeric(38,0),
    occupancy_t_2	numeric(38,0),
    availability_t_2	numeric(38,0),
    occupancy_t_3	numeric(38,0),
    availability_t_3	numeric(38,0),
    occupancy_t_7	numeric(38,0),
    availability_t_7	numeric(38,0),
    occupancy_t_14	numeric(38,0),
    availability_t_14	numeric(38,0),
    data_freshness	date
);

create table demand360.d360_occupancy (
	city text,
	city_id numeric(38),
	comp_set_id numeric(38),
	target_date date,
	total_rooms numeric,
	units_occupied numeric,
	load_date date default current_date
);

create table rm_platform.compset_unit_agg
(
    unit_id numeric(38,0),
    target_date date,
    distance_miles numeric,
    sum_booked_price numeric,
    count_booked_units numeric,
    sum_unbooked_price numeric,
    count_unbooked_units numeric,
    sum_is_available numeric
);
alter table rm_platform.compset_unit_agg add column load_date date default current_date;


create table rategain.hotel_rates
(
    hotel_id numeric(38,0),
    city_id numeric(38,0),
    mega_neighborhood text,
    checkin_date date,
    checkout_date date,
    star_rating numeric(38,1),
    min_rate numeric
);
alter table rategain.hotel_rates add column load_date date default current_date;


create table rm_platform.yoy_airdna_occupancy_change
(
    snapshot_date	date,
    target_date	date,
    city	text,
    bedroom_count	numeric(38,0),
    last_year_booked_volume	numeric(38,0),
    last_year_bookable_volume	numeric(38,0),
    booked_volume	numeric(38,0),
    bookable_volume	numeric(38,0),
    yoy_percent_change	numeric
);
alter table rm_platform.yoy_airdna_occupancy_change add column load_date date default current_date;


create table rm_platform.health_score_latest
(
    snapshot_date 	date,
    city	text,
    city_id	numeric(38,0),
    property_size	text,
    num_units	numeric(38,0),
    score	numeric,
    timestamp	timestamp,
    bp_version	numeric(38,0),
    to_version	numeric(38,0),
    hs_version	numeric(38,0)
);

create table rm_platform.market_booking_progress
(
    city	text,
    city_id	numeric(38,0),
    target_date	date,
    snapshot_date	date,
    booking_pct	numeric,
    property_size	text
);

create table rm_platform.target_occ_rate
(
    city	text,
    city_id	numeric(38,0),
    property_size	text,
    target_date	date,
    occ_rate	numeric
);

create table flatbook.buildings
(
	id numeric(38,0),
	created_at timestamp,
	updated_at timestamp,
	name text,
	city_id numeric(38,0),
	street_numeric text,
	street text,
	state text,
	country text,
	postal_code varchar(28),
	state_code text,
	country_code text,
	longitude float,
	latitude float,
	town text,
	address text,
	street_address text,
	timezone text,
	internal_ref text,
	display_name text,
	closed_loop bool
);

create table flatbook.cities
(
	id numeric(38),
	"name" text,
	lat numeric(8,5),
	lng numeric(8,5),
	created_at timestamp,
	updated_at timestamp,
	area_codes text,
	regional_manager_id numeric(38),
	backup_regional_manager_id numeric(38),
	country text,
	currency varchar(12),
	timezone text,
	concierge_responsible_id numeric(38),
	description text,
	getting_around text,
	playlist text,
	abbreviation text,
	inquiry_email text,
	crib_available numeric(38),
	air_mattresses numeric(38),
	vat numeric,
	additional_tax numeric,
	master_door_code text,
	effective_tax numeric,
	asana_ops_project_id text,
	utilities_drive_folder text,
	hours_notice_to_book numeric(38),
	is_test bool,
	slack_channel_name text,
	default_storage_location_id numeric(38),
	city_email text,
	gladly_inbox_id text,
	country_code text
);

create table flatbook.date_pricings
(
	id numeric(38,0),
	unit_id numeric(38,0),
	price_dt date,
	price float,
	created_at timestamp,
	updated_at timestamp,
	min_night_stay numeric(38,0)
);

create table flatbook.inquiries
(
	id numeric(38,0),
	status text,
	inquiry_dt date,
	unit_id numeric(38,0),
	check_in_dt date,
	check_out_dt date,
	website text,
	email text,
	available text,
	quote_price numeric,
	quote_currency text,
	offer_price numeric,
	offer_currency text,
	creator_id numeric(38,0),
	created_at timestamp,
	updated_at timestamp,
	rental_site_id numeric(38,0),
	state text,
	final_currency text,
	deposit numeric,
	final_net_price numeric,
	final_gross_price numeric,
	security_deposit bool,
	booked_at timestamp,
	cleaning_fee numeric,
	referring_inquiry_id numeric(38,0),
	google_calendar_one_week bool,
	instant_booking bool,
	air_mattresses_requested numeric(38,0),
	language text,
	uniq_key text,
	invoice_sent_at timestamp,
	guest_notified bool,
	followers_notified bool,
	security_deposit_amount numeric,
	security_deposit_received_dt timestamp,
	check_in_time timestamp,
	check_out_time timestamp,
	risk_resolver_id numeric(38,0),
	guest_nb numeric(38,0),
	guest_notified_after_checkin bool,
	on_hold_at timestamp,
	checkin_completed_at timestamp,
	hospitality_agent_id numeric(38,0),
	door_code_added_at timestamp,
	door_code_removed_at timestamp,
	flatbook_box bool,
	post_trip_survey_sent bool,
	guest_type text,
	guest_reason_stay text,
	account_id numeric(38,0),
	survey_send_count numeric(38,0),
	security_deposit_damages text,
	keep_security_deposit_at timestamp,
	contact_details_confirmed bool,
	external_booking_id text,
	external_thread_link text,
	in_person_at timestamp,
	id_requested_at timestamp,
	codes_sent_at timestamp,
	checkout_completed_at timestamp,
	in_person_checkout_at timestamp,
	booking_com_reservation_id numeric(38,0),
	ms_past_booking bool,
	payment_method text,
	id_approval_dt timestamp,
	photo_id_state text,
	uniq_key_id_upload text,
	type text,
	ink_block_registered text,
	customer_id numeric(38,0),
	credit_card_requested_at timestamp,
	valid_credit_card bool,
	upsell_payment_requested_at timestamp,
	booking_payment_requested_at timestamp,
	disable_booking_confirmation_email bool,
	airbnb_verified bool,
	eta text,
	arrival_transportation_method text,
	garage_meetup bool,
	working_phone_at_check_in bool,
	pre_check_in_completed_at timestamp,
	arrival_details_confirmed bool,
	expedia_booking_id numeric(38,0),
	marked_high_fraud_risk bool,
	locked timestamp,
	marked_fraud timestamp,
	promo_code text,
	rental_agreement_accepted_at timestamp,
	effective_tax_rate numeric,
	account_reconciled_at timestamp,
	check_in_actions_completed bool,
	under_21_document_received bool,
	requires_verification bool,
	netsuite_id numeric(38,0),
	source text,
	unit_allocation text,
	gladly_id text,
	bgc_status text,
	confirmation_code text,
	shuffle_status text,
	netsuite_unit_id_status text,
	experiments text,
	netsuite_finalized_shufflings_synced_at timestamp,
	pre_shuffle_unit_id numeric(38,0),
	listing_id numeric(38,0)
);

create table flatbook.internal_holds
(
	id numeric(38,0),
	start_at timestamp,
	end_at timestamp,
	title text,
	unit_id numeric(38,0),
	created_at timestamp,
	updated_at timestamp,
	uniq_key text,
	creator_id numeric(38,0),
	remind_me bool,
	relocation bool,
	last_reminder_dt timestamp,
	state text,
	internal_hold_type_id numeric(38,0),
	notes text,
	checklist_task_created_at timestamp,
	archived_at timestamp,
	previous_hold_type text,
	booking_date_adjustment_request_expiry_time timestamp
);

create table flatbook.lease_inquiries
(
	id numeric(38,0),
	city text,
	neighborhood text,
	bedroom_count text,
	price_low text,
	price_high text,
	movein_on text,
	lease_duration text,
	anything_else text,
	current_address text,
	created_at timestamp,
	updated_at timestamp,
	unit_id numeric(38,0),
	rent_paid numeric,
	length_of_lease numeric(38,0),
	landlord_name text,
	landlord_phone text,
	name_of_employer text,
	position_held text,
	position_since_date date,
	avg_monthly_salary numeric,
	start_dt date,
	end_dt date,
	state text,
	link_to_documents text,
	uniq_key text,
	previous_start_dt date,
	previous_end_dt date,
	security_deposit numeric,
	category text,
	signed_dt date,
	salesperson_id numeric(38,0),
	stripe_customer_id text,
	currency text,
	account_id numeric(38,0),
	booking_mode text,
	rental_site_id numeric(38,0),
	gladly_id text
);

create table flatbook.units_derived
(
    id	numeric(38,0),
    airbnb_id	numeric(38,0),
    internal_ref	text,
    br_count	numeric(38,0),
    city	text,
    neighborhood	text,
    address	text,
    address_adj	text,
    source	text,
    currency	text,
    life_status	text,
    sign_date	timestamp,
    availability_start_dt	timestamp,
    final_guest_ready_dt	timestamp,
    bookable_at	date,
    approx_dead_date	date,
    building_ref_adj	text
);

create table flatbook.units (
	id numeric(38,0),
	homeaway_nbr numeric(38,0),
	internal_ref text,
	town text,
	br_count numeric(38,0),
	ad_name text,
	availability_start_dt date,
	availability_end_dt date,
	currency text,
	homeaway_subscription text,
	base_monthly_price numeric,
	base_weekly_price numeric,
	base_nightly_price numeric,
	address text,
	inquiry_email text,
	links text,
	creator_id numeric(38,0),
	created_at timestamp,
	updated_at timestamp,
	sublet_application_id numeric(38,0),
	cross_street text,
	airport_taxi_cost numeric,
	quick_pitch text,
	downtown_public_transport_minutes numeric(38,0),
	downtown_driving_minutes numeric(38,0),
	building_access text,
	floor_of_the_building numeric(38,0),
	sleeps numeric(38,0),
	bed_sizes_old text,
	nbr_bathrooms numeric,
	dishwasher bool null,
	air_conditioning bool null,
	special_unit_access_info text,
	vacuum bool null,
	iphone_in_unit bool null,
	pets bool null,
	square_footage numeric(38,0),
	security_deposit numeric(38,0),
	air_matress numeric(38,0),
	dining_area_seats_count numeric(38,0),
	postal_code text,
	stove bool null,
	oven bool null,
	microwave bool null,
	fitness_room_or_equipment bool null,
	television bool null,
	satellite_or_tv_cable bool null,
	dvd_player bool null,
	pool_table bool null,
	ping_pong_table bool null,
	foosball bool null,
	communal_pool bool null,
	private_pool bool null,
	hot_tub bool null,
	sauna bool null,
	steam_room bool null,
	outdoor_grill bool null,
	regional_manager_id numeric(38,0),
	google_maps_link text,
	elevator text,
	unit_access text,
	garbage_information text,
	recycling_information text,
	floor_type text,
	wifi_password text,
	wifi_ssid text,
	neighborhood_text text,
	ha_summary text,
	airbnb_summary text,
	description text,
	headline text,
	closest_metro_station text,
	washer_dryer_instructions text,
	nearest_laundromat_name text,
	nearest_laundromat_distance_in_minutes numeric(38,0),
	washer_dryer_quality numeric(38,0),
	average_wash_time numeric(38,0),
	average_dry_time numeric(38,0),
	wifi_configuration_username text,
	wifi_configuration_password text,
	uniq_key text,
	clean bool null,
	cleaning_fee numeric,
	kids_friendly bool null,
	google_street_view_link text,
	safety_of_the_area text,
	latitude numeric,
	longitude numeric,
	country text,
	state text,
	state_code text,
	street_address text,
	country_code text,
	sublet_contract_id numeric(38,0),
	cost_per_day numeric,
	gross_rent_offered numeric,
	followers text,
	airbnb_id numeric(38,0),
	city_id numeric(38,0),
	timezone text,
	location_extra_sheets text,
	contract_start_dt timestamp,
	contract_end_dt timestamp,
	source_id numeric(38,0),
	brand_id numeric(38,0),
	unique_thingy text,
	auto_door_code bool null,
	programming_code text,
	building_id numeric(38,0),
	property_type text,
	backup_regional_manager_id numeric(38,0),
	disclaimer text,
	neighborhood_id numeric(38,0),
	airbnb_calendar_id numeric(38,0),
	concierge_responsible_id numeric(38,0),
	french_ad_name text,
	unique_space_content text,
	unique_neighborhood_content text,
	unique_getting_around_content text,
	fireplace bool null,
	buzzer bool null,
	front_desk bool null,
	carbon_monoxide_detector bool null,
	first_aid_kit bool null,
	fire_extinguisher bool null,
	lockbox_friendly bool null,
	wheelchair text,
	washer bool null,
	dryer bool null,
	laundry_in_building bool null,
	outdoor_space text,
	smoke_detector bool null,
	coffee_maker bool null,
	floor_plan text,
	apt_numeric text,
	default_network_name text,
	default_network_password text,
	hdmi_cord bool null,
	private_parking_with_unit bool null,
	private_parking_details text,
	free_street_parking_details text,
	paid_street_parking_details text,
	paid_parking_lot_details text,
	free_parking_lot_details text,
	free_street_parking bool null,
	paid_street_parking bool null,
	free_parking_lots_nearby bool null,
	paid_parking_lots_nearby bool null,
	classification text,
	street text,
	street_numeric text,
	live bool null,
	laundry_notes text,
	is_in_person_checkin bool null,
	homeaway_internal_id text,
	show_on_booking_website bool null,
	booking_com_room_id numeric(38,0),
	dead_reasoning text,
	shutdown_and_relocated bool null,
	disagreeable_loss bool null,
	fitness_room_or_equipment_notes text,
	pool_notes text,
	life_status text,
	unlisted_reasoning text,
	bookingcom_hotel_id numeric(38,0),
	booking_com_ad_name text,
	should_be_on_bookingcom bool null,
	cleaning_admin_id numeric(38,0),
	guest_access text,
	welcome_book text,
	booking_com_rate_id numeric(38,0),
	partner_id numeric(38,0),
	point_of_contact_id numeric(38,0),
	year_built numeric(38,0),
	alarm bool null,
	alarm_company text,
	alarm_password text,
	insurance_company text,
	insurance_numeric text,
	circuit_breaker_image text,
	circuit_breaker_details text,
	cleaning_company_id numeric(38,0),
	estimated_cleaning_duration numeric(38,0),
	key_instructions_for_check_out text,
	min_night_stay_override numeric(38,0),
	initial_contract_doc_url text,
	initial_partner_name text,
	final_guest_ready_dt date,
	guest_check_in_instructions text,
	get_check_in_actions text,
	location_score_id numeric(38,0),
	nbr_kitchens numeric,
	photo_status varchar(80),
	photo_status_updated_at timestamp,
	display_nightly_price numeric(10,2),
	design_style text,
	former_ad_names text,
	designer_name text,
	available_for_future_booking bool null,
	bookable_at timestamp,
	fitness_book text,
	furniture_type text,
	expedia_room_id varchar(200),
	expedia_rate_id varchar(200),
	expedia_hotel_id numeric(38,0),
	private_parking_with_unit_free bool null,
	tax_zone_id numeric(38,0),
	corporate_sales_booking bool null,
	long_term_custom_pitch text,
	long_term_title text,
	long_term_available_date date,
	sfdc_id varchar(72),
	special_considerations text,
	backbone_id numeric(38,0),
	str_license_numeric text,
	netsuite_id numeric(38,0),
	hk_notes text,
	connected_home_unit_id text,
	max_night_stay_override numeric(38,0),
	connected_home_status text,
	hotel_license_numeric text,
	private_entrance bool null,
	mail_instructions text,
	package_instructions text,
	pets_allowed bool null,
	esa_pets_allowed bool null,
	therapy_pets_allowed bool null,
	service_pets_allowed bool null,
	pet_restrictions text,
	chekin_housing_id text,
	external_government_name text,
	residence_product bool null,
	hotel_product bool null
);

create table rategain.active_units_neighborhood
(
    unit_id	numeric(38,0),
    neighborhood	text,
    mega_neighborhood	text,
    neighborhood_id	numeric(38,0),
    city	text,
    city_id	numeric(38,0),
    building_id	numeric(38,0),
    br_count	numeric(38,0),
    internal_ref	text,
    address	text,
    location_id	text
);

create table demand360.capacity
(
    property_id	numeric(38,0),
    start_date	date,
    end_date	date,
    capacity	numeric(38,0),
    file_ref_datetime_str	text,
    dw_load_date	date
);

create table demand360.compset
(
    subscriber_prop_id	numeric(38,0),
    comp_set_id	numeric(38,0),
    as_of_date	date,
    type	text,
    handoff_prop_id	numeric(38,0),
    tc_prop_id	numeric(38,0),
    rubicon_prop_id	numeric(38,0),
    provider_prop_id	numeric(38,0),
    future_id	text,
    name	text,
    address	text,
    city	text,
    state	text,
    country	text,
    postal_code	text,
    room_count	numeric(38,0),
    group_data_indicator	text,
    last_update_date	date,
    file_ref_datetime_str	text,
    dw_load_date date
);

create table demand360.file_group
(
    subscriber_prop_id	numeric(38,0),
    comp_set_id	numeric(38,0),
    as_of_date	date,
    stay_date	date,
    hotel_group_blk_comm	numeric(38,0),
    hotel_group_room_nights	numeric(38,0),
    market_group_blk_comm	numeric(38,0),
    market_group_room_nights	numeric(38,0),
    hotel_unsold_block	numeric(38,0),
    market_unsold_block	numeric(38,0),
    file_ref_datetime_str	text,
    dw_load_date	date
);

create table demand360.file_group_h
(
    subscriber_prop_id	numeric(38,0),
    comp_set_id	numeric(38,0),
    as_of_date	date,
    stay_date	date,
    hotel_group_blk_comm	numeric(38,0),
    hotel_group_room_nights	numeric(38,0),
    market_group_blk_comm	numeric(38,0),
    market_group_room_nights	numeric(38,0),
    hotel_unsold_block	numeric(38,0),
    market_unsold_block	numeric(38,0),
    file_ref_datetime_str	text,
    dw_load_date	date
);

create table demand360.market_segment
(
    segment_code	numeric(38,0),
    market_segment_group	text,
    market_segment	text,
    market_segment_detail	text,
    dw_load_date	date
);

create table demand360.sources
(
    source_code	numeric(38,0),
    source	text,
    source_type	text,
    dw_load_date	date
);

create table demand360.standard
(
    subscriber_prop_id	numeric(38,0),
    comp_set_id	numeric(38,0),
    currency_code	text,
    as_of_date	date,
    stay_date	date,
    source_detail_code	numeric(38,0),
    market_segment_detail_code	numeric(38,0),
    hotel_arrivals	numeric(38,0),
    hotel_nights_arriving	numeric(38,0),
    hotel_room_nights	numeric(38,0),
    hotel_revenue	numeric(18,2),
    market_arrivals	numeric(38,0),
    market_nights_arriving	numeric(38,0),
    market_room_nights	numeric(38,0),
    market_revenue	numeric(18,2),
    hotel_lead_time_same_day	numeric(38,0),
    hotel_lead_time_1_3_days	numeric(38,0),
    hotel_lead_time_4_7_days	numeric(38,0),
    hotel_lead_time_8_14_days	numeric(38,0),
    hotel_lead_time_15_30_days	numeric(38,0),
    hotel_lead_time_31_days	numeric(38,0),
    market_lead_time_same_day	numeric(38,0),
    market_lead_time_1_3_days	numeric(38,0),
    market_lead_time_4_7_days	numeric(38,0),
    market_lead_time_8_14_days	numeric(38,0),
    market_lead_time_15_30_days	numeric(38,0),
    market_lead_time_31_days	numeric(38,0),
    file_ref_datetime_str	text,
    dw_load_date	date
);

create table demand360.standard_h
(
    subscriber_prop_id	numeric(38,0),
    comp_set_id	numeric(38,0),
    currency_code	text,
    as_of_date	date,
    stay_date	date,
    source_detail_code	numeric(38,0),
    market_segment_detail_code	numeric(38,0),
    hotel_arrivals	numeric(38,0),
    hotel_nights_arriving	numeric(38,0),
    hotel_room_nights	numeric(38,0),
    hotel_revenue	numeric(18,2),
    market_arrivals	numeric(38,0),
    market_nights_arriving	numeric(38,0),
    market_room_nights	numeric(38,0),
    market_revenue	numeric(18,2),
    hotel_lead_time_same_day	numeric(38,0),
    hotel_lead_time_1_3_days	numeric(38,0),
    hotel_lead_time_4_7_days	numeric(38,0),
    hotel_lead_time_8_14_days	numeric(38,0),
    hotel_lead_time_15_30_days	numeric(38,0),
    hotel_lead_time_31_days	numeric(38,0),
    market_lead_time_same_day	numeric(38,0),
    market_lead_time_1_3_days	numeric(38,0),
    market_lead_time_4_7_days	numeric(38,0),
    market_lead_time_8_14_days	numeric(38,0),
    market_lead_time_15_30_days	numeric(38,0),
    market_lead_time_31_days	numeric(38,0),
    file_ref_datetime_str	text,
    dw_load_date	date
);

create table utils.dates (
	dt date,
	yyyymmdd text,
	yyyy_mm_dd text
);

create table utils.dba_serie_180 (
	dba numeric(38)
);

create table rm_platform.radii
(
distance_miles numeric(38,2)
);

create table rm_platform.booking_prob
(
    snapshot_date	date,
    target_date	date,
    property_id	text,
    unit_id	numeric(38,0),
    num_bedrooms	numeric,
    current_price	numeric,
    advertised_price_usd	numeric,
    price_multiplier	numeric,
    booking_probability	numeric,
    fitted_booking_prob	numeric,
    dc_slope	numeric,
    dc_intercept	numeric,
    dc_rvalue	numeric,
    status	numeric(38,0)
);

create table rm_platform.compset_historic
(
    target_date date,
    id numeric(38,0),
    neighborhood text,
    bedrooms numeric(38,0),
    max_guests numeric(38,0),
    adr numeric,
    booked numeric(38,0),
    bookable numeric(38,0)
);
alter table rm_platform.compset_historic add column load_date date default current_date;

create table rm_platform.airdna_neighborhood
(
    neighborhood text,
    city text
);

create table rm_platform.table_load_stat
(
    source_dataset text default null,
    target_table text,
    count_records numeric,
    load_date date default current_date,
    loaded_at timestamp default current_timestamp
);

create table rm_platform.comp_price_ratio_automation
(
    city	text,
    building_internal_ref	text,
    br_count	numeric(38,0),
    dba_lower_bound	numeric(38,0),
    dba_upper_bound	numeric(38,0),
    airbnb_min_ratio	numeric(38,2),
    airbnb_max_ratio	numeric(38,2),
    hotel_min_ratio	numeric(38,2),
    hotel_max_ratio	numeric(38,2),
    comp_key	text,
    price_min	numeric(38,0)
);

create table rm_platform.automation_blackout_dates
(
    city	text,
    building_internal_ref	text,
    br_count	numeric(38,0),
    blackout_date date
);

create table rm_platform.ltr_price_changes
(
    unit_id	numeric(38,0),
    target_date date,
    price numeric(38,0),
    city_id numeric(38,0),
    building_id numeric(38,0),
    beds numeric(38,0)
);

create table rm_platform.small_segment_ltr_price_changes
(
    unit_id	numeric(38,0),
    target_date date,
    price numeric(38,0),
    city_id numeric(38,0),
    building_id numeric(38,0),
    br_count numeric(38,0),
    load_date date
);

create table rm_platform.ltr_pricing_limits
(
city	text,
building_id	numeric(38,0),
building_ref	text,
br_count	numeric(38,0),
rent	numeric(38,0),
ltr_price	numeric(38,0),
ltr_floor	numeric(38,0),
ym_upper_limit	numeric(38,2),
ym_lower_limit	numeric(38,2),
dba_lower_limit numeric(38,0),
dba_upper_limit numeric(38,0)
);

create table rm_platform.occupancy_multiplier
(
    city_id numeric(38,0),
    city text,
    segment_size_lower numeric(38,0),
    segment_size_upper numeric(38,0),
    or_lower numeric(38,2),
    or_upper numeric(38,2),
    price_factor numeric(38,2)
);

create table rm_platform.price_velocity_automation
(
    city_id numeric(38,0),
    city text,
    segment_size_lower numeric(38,0),
    segment_size_upper numeric(38,0),
    dba_lower numeric(38,0),
    dba_upper numeric(38,0),
    pickup_lower numeric(38,2),
    pickup_upper numeric(38,2),
    price_change_lower numeric(38,2),
    price_change_upper numeric(38,2)
);

create table rm_platform.price_reduction_1
(
    unit_id	numeric(38,0),
    target_date date,
    price numeric(38,0),
    from_price numeric(38,0),
    city_id numeric(38,0),
    building_id numeric(38,0),
    br_count numeric(38,0),
    load_date date
);

create table rm_platform.covid_booking_progress
(
    city	text,
    city_id	numeric(38,0),
    target_date	date,
    snapshot_date	date,
    booking_pct	numeric,
    property_size	text
);

create table rm_platform.availability_change_automation
(
    unbooked_room_min numeric(38,0),
    unbooked_room_max numeric(38,0),
    dba_lower numeric(38,0),
    dba_upper numeric(38,0),
    bookable_delta_lower numeric(38,0),
    bookable_delta_upper numeric(38,0),
    price_change_lower numeric(38,2),
    price_change_upper numeric(38,2)
);

create table rm_platform.rmp_item_list
(
 item_id text,
 item_grain text,
 start_date date default current_date,
 end_date date default current_date,
 notes text,
 updated_at timestamp default current_timestamp
);

create table rm_platform.price_elasticity_experiment_input
(
    city             text,
    building_id      numeric(38,0),
    building_ref     text,
    unit_id          numeric(38,0),
    bedroom_count    numeric(38,0),
    snapshot_date    date,
    target_date      date,
    price_multiplier numeric(38,2)
);

create table rm_platform.price_elasticity_experiment
(
    city_id         numeric(38,0),
    city            text,
    building_id     numeric(38,0),
    building_ref    text,
    unit_id         numeric(38,0),
    bedroom_count   numeric(38,0),
    target_date     date,
    price           numeric(38,2),
    from_price      numeric(38,2),
    snapshot_date   date,
    load_date       date
);

create table rm_platform.yesterday_elasticity_changes
(
    unit_id         numeric(38,0),
    created_date    date,
    target_date     date,
    price_multiplier           numeric(38,4)
);

create table rm_platform.cdm_agg_ue_daily
(
    unit_id	                        numeric(38,0),
    date	                        date,
    days_on_str	                    numeric(38,0),
    date_status	                    text,
    date_status_derived	            text,
    table_source	                text,
    date_status_id	                numeric(38,0),
    str_base	                    numeric(38,4),
    str_cleaning	                numeric(38,4),
    str_incidentals	                numeric(38,4),
    str_channel_commission	        numeric(38,4),
    str_discounts	                numeric(38,4),
    str_cancelled_stay	            numeric(38,4),
    str_cancellation_voucher_stay   numeric(38,4),
    str_cancelled	                numeric(38,4),
    str_cancellation_voucher	    numeric(38,4),
    str_net	                        numeric(38,4),
    str_room	                    numeric(38,4),
    str_total	                    numeric(38,4),
    ltr_base	                    numeric(38,4),
    ltr_cleaning	                numeric(38,4),
    ltr_incidentals	                numeric(38,4),
    ltr_channel_commission	        numeric(38,4),
    ltr_discounts	                numeric(38,4),
    ltr_cancelled_stay	            numeric(38,4),
    ltr_cancellation_voucher_stay	numeric(38,4),
    ltr_cancelled	                numeric(38,4),
    ltr_cancellation_voucher	    numeric(38,4),
    ltr_net	                        numeric(38,4),
    ltr_room	                    numeric(38,4),
    ltr_total	                    numeric(38,4),
    net_rev	                        numeric(38,4),
    room_rev	                    numeric(38,4),
    total_rev	                    numeric(38,4),
    base_rev	                    numeric(38,4),
    cleaning_rev	                numeric(38,4),
    incidentals_rev	                numeric(38,4),
    channel_commission_rev	        numeric(38,4),
    discounts_rev	                numeric(38,4),
    cancelled_stay_rev	            numeric(38,4),
    cancellation_voucher_stay_rev	numeric(38,4),
    cancelled_rev	                numeric(38,4),
    cancellation_voucher_rev	    numeric(38,4),
    cash_payment	                numeric(38,4),
    credit_payment	                numeric(38,4)
);

create table rm_platform.price_guardrails
(
    city_id         numeric(38,0),
    city            text,
    building_id     numeric(38,0),
    building_ref    text,
    bedroom_count   numeric(38,0),
    dba_lower       numeric(38,0),
    dba_upper       numeric(38,0),
    price_min       numeric(38,0),
    price_max       numeric(38,0)
);

create table rm_platform.bldg_br_booking_curve
(
    city                text,
    city_id             numeric(38,0),
    building_ref        text,
    property_size       text,
    property_size_true  text,
    target_date         date,
    dba                 numeric(38,0),
    booking_pct         numeric(38,18),
    old_sum             numeric(38,18),
    or_adjustment       numeric(38,18),
    new_sum             numeric(38,18),
    adjusted_bpc        numeric(38,18)
);

create table rm_platform.currency_exchange_rates
(
    id      numeric(38,0),
    date    date,
    base    text,
    target  text,
    rate    numeric(38,10)
);