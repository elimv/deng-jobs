select
    hotel_id,
    city_id,
    hotelname,
    address,
    mega_neighborhood,
    city,
    state,
    country,
    nvl(latitude,0) as latitude,
    nvl(longitude,0) as longitude,
    propertytype,
    nvl(starrating,0) as starrating
from dwh.rategain.hotellist_neighborhood