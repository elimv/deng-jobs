WITH avg_checkin_date_price as (
SELECT
  hotelid,
  wshotelname as hotel,
  checkindate,
  mappedroomtype,
  avg(exclusiverate)::int as avgexclusiverate
FROM {{dwh_db}}.rategain.response
WHERE 1=1
    and shopdate between dateadd('day',-30,current_date) and current_date
    and checkindate between dateadd('day',14,current_date) and dateadd('day',180,current_date)
    and isactive = True
    and availability = 'AV'
    and mappedroomtype not in ('','Miscellaneous')
    and exclusiverate !=0
GROUP BY 1,2,3,4
),

median_room_price as (
SELECT
  hotelid,
  hotel,
  mappedroomtype,
  median(avgexclusiverate) as median_price
FROM avg_checkin_date_price
GROUP BY 1,2,3
),

room_rank as (
SELECT
    hotelid,
    hotel,
    mappedroomtype,
    row_number() over(partition by hotelid order by median_price asc) as price_rank
FROM median_room_price
)

SELECT
 rr.hotelid,
 rr.hotel,
 rr.mappedroomtype as comp_roomtype
FROM room_rank rr
WHERE rr.price_rank = 1

