select distinct neighborhood, city
from {{ dwh_db }}.airdna.daily_properties_new_latest
where 1=1
and neighborhood is not null

