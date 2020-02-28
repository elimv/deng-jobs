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
from flatbook.cities
where load_date = (select max(load_date) from flatbook.cities)

