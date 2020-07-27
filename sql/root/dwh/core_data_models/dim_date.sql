{{
    config(
        materialized='incremental',
        unique_key='date',
        schema = "staging" 
    )
}}

SELECT
to_date(date::timestamp_ntz) as date,
to_date(date_trunc('week', date::timestamp_ntz)) as week_start_date,
to_date(date_trunc('month', date::timestamp_ntz)) as month_start_date,
to_date(last_day(date::timestamp_ntz)) as month_end_date,
year(date::timestamp_ntz) as year, 
quarter(date::timestamp_ntz) as quarter_of_year,
month(date::timestamp_ntz) as month,
monthname(date::timestamp_ntz) as month_name,
week(date::timestamp_ntz) as week_number,
dayname(date::timestamp_ntz) as day_name,
dayofmonth(date::timestamp_ntz) as day_of_month,
dayofyear(date::timestamp_ntz) as day_of_year,
day(last_day(date::timestamp_ntz)) as days_in_month,
case  
				when dayname(date::timestamp_ntz) in ('Sun', 'Sat') then 
                 'Weekend'
				else 'Weekday' end as weekday_ind,
case 
				when month(date::timestamp_ntz) = 1 and day(date::timestamp_ntz) = 1 then  
				'Holiday'
                
                when month(date::timestamp_ntz) = 1 and dayname(date::timestamp_ntz) = 'Mon' and day(date::timestamp_ntz) between 15 and 21 then  
				'Holiday'
                
                when month(date::timestamp_ntz) = 5 and dayname(date::timestamp_ntz) = 'Mon' and day(date::timestamp_ntz) > 24 then  
				'Holiday'
                
                when month(date::timestamp_ntz) = 7 and day(date::timestamp_ntz) in (3,4) and dayname(date::timestamp_ntz) = 'Fri' then  
				'Holiday'
                
                when month(date::timestamp_ntz) = 7 and day(date::timestamp_ntz) in (5,4) and dayname(date::timestamp_ntz) = 'Mon' then  
				'Holiday'
                
                when month(date::timestamp_ntz) = 9 and dayname(date::timestamp_ntz) = 'Mon' and day(date::timestamp_ntz) < 8 then  
				'Holiday'
                
                when month(date::timestamp_ntz) = 11 and dayname(date::timestamp_ntz) = 'Thu' and day(date::timestamp_ntz) between 22 and 28 then  
				'Holiday'
                
                when month(date::timestamp_ntz) = 11 and dayname(date::timestamp_ntz) = 'Fri' and day(date::timestamp_ntz) between 23 and 29 then  
				'Holiday'
                
                when month(date::timestamp_ntz) = 12 and day(date::timestamp_ntz) = 25 then  
				'Holiday'
				
				else
				'Not-Holiday' end as us_holiday_ind
FROM {{source('flatbook', 'dates')}} 

{% if is_incremental() %}
  WHERE date > (select max(date) from {{ this }} ) 
{% endif %}