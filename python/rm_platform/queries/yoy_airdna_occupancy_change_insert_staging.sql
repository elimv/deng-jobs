insert into {{ dwh_db  }}.staging.yoy_airdna_occupancy_change
(
with airdna_cities as
 (
    select
         id as sonder_city_id,
         case when name = 'New York City' then 'New York'
              when name = 'Washington D.C.' then 'Washington'
              else name end as airdna_city_name,
         lat,
         lng,
         regional_manager_id,
         backup_regional_manager_id,
         country,
         currency,
         timezone,
         concierge_responsible_id,
         description,
         getting_around,
         playlist,
         abbreviation,
         inquiry_email,
         crib_available,
         air_mattresses,
         vat,
         additional_tax,
         master_door_code,
         effective_tax,
         asana_ops_project_id,
         utilities_drive_folder,
         hours_notice_to_book,
         is_test,
         slack_channel_name
    from prod_repl.flatbook_public.cities
    where _fivetran_deleted = FALSE
 ),

this_year_otb as
 (
     select
         target_date,
         count(case when status in ('R') then 1 end) as reservations_OTB,
         count(case when status in ('R', 'A') then 1 end) as bookable,
         reservations_OTB / nullif(bookable, 0) as occ_OTB,
         city,
         bedrooms
     from dwh.airdna.daily_calendars_new_latest C
     join dwh.airdna.daily_properties_new_latest P using (property_id)
     where datediff(day, current_date, target_date) between 0 and 365 and
        (status != 'R' or booked_date is not null) and
        listing_type = 'Entire home/apt' and
        listing_title not ilike '%sonder%' and
        property_id ilike 'ab-%' and
        max_guests between (2 * bedrooms) and (2 * bedrooms + 2) and
        (minimum_stay <= 2 or minimum_stay is null) and
        average_daily_rate_native between 45 and 2000 and
        city in (select airdna_city_name from airdna_cities)
     group by
         target_date,
         city,
         bedrooms
 ),

last_year_otb as
 (
     select
         dateadd(day, 364, target_date) as target_date,
         count(case when status in ('R') and booked_date <= dateadd(day, -364, current_date) then 1 end) as reservations_OTB,
         count(case when status in ('R', 'A') then 1 end) as bookable,
         reservations_OTB / nullif(bookable, 0) as occ_OTB,
         city,
         bedrooms
     from dwh.airdna.historic_bookings H
     join dwh.airdna.daily_properties_new_latest P using (property_id)
     where
        P.report_date >= dateadd(day, -364, current_date) and
        -- Property characteristics
        (status != 'R' or booked_date is not null) and
        listing_type = 'Entire home/apt' and
        listing_title not ilike '%sonder%' and
        max_guests between (2 * bedrooms) and (2 * bedrooms + 2) and
        (minimum_stay <= 2 or minimum_stay is null) and
        average_daily_rate_native between 45 and 2000 and
        city in (select airdna_city_name from airdna_cities)
     group by
         target_date,
         city,
         bedrooms
 )

select
     current_date as snapshot_date,
     target_date,
     city,
     bedrooms as bedroom_count,
     last_year_otb.reservations_OTB as last_year_booked_volume,
     last_year_otb.bookable as last_year_bookable_volume,
     this_year_otb.reservations_OTB as booked_volume,
     this_year_otb.bookable as bookable_volume,
     nvl((this_year_otb.occ_OTB - last_year_otb.occ_OTB),0) as yoy_percent_change
from this_year_otb
join last_year_otb using (target_date, city, bedrooms)
order by
 target_date,
 city,
 bedrooms

)
