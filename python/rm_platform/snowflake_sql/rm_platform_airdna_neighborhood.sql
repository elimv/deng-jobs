select distinct neighborhood, city
from dwh.airdna.daily_properties_latest
where 1=1
and neighborhood is not null

