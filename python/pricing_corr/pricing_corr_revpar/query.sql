insert into prod_repl.dashboards.pricing_corr_revpar (
with data as (
    with or_filter as (
        select distinct p.property_id
        , coalesce(1.0 * sum(case when status = 'R' then 1 else 0 end) / nullif(count(case when status in ('A','R') then 1 end), 0), 0) as occ_rate
        from dwh.airdna.daily_properties_new_latest p
        left join dwh.airdna.historic_bookings h on (h.property_id = substr(p.property_id, 4))
        where target_date between '2018-07-01' and '2019-06-30'
        and price_usd >= 45 and price_usd <= 2000
        and listing_type = 'Entire home/apt'
        and coalesce(listing_title,'') not ilike '%%sonder%%'
        and bedrooms < 7 and bedrooms >= 0
        and max_guests <= 2*bedrooms + 2
        and (minimum_stay <= 4 or minimum_stay is null)
        group by 1
     )
    select c.property_id
    , case when p.city = 'Washington' then 'Washington D.C.'
        when p.city = 'New York' then 'New York City'
        else p.city end as city
    , p.bedrooms as br_count
    , c.target_date as date
    , coalesce(sum(case when status = 'R' then price_usd else 0 end),0) as rev
    , nullif(count(case when status in ('A','R') then 1 end), 0) as available_days
    from dwh.airdna.daily_calendars_new_latest c
    left join dwh.airdna.daily_properties_new_latest p on (c.property_id = p.property_id)
    left join or_filter o on (c.property_id = o.property_id)
        where price_usd >= 45 and price_usd <= 2000
        and p.listing_type = 'Entire home/apt'
        and coalesce(p.listing_title,'') not ilike '%%sonder%%'
        and p.bedrooms < 7 and p.bedrooms >= 0
        and max_guests <= 2*p.bedrooms + 2
        and (minimum_stay <= 4 or minimum_stay is null)
        and o.occ_rate >= 0.3
    group by 1,2,3,4
)
select d.city
    , d.date
    , d.br_count
    , sum(d.rev) as str_rev
    , sum(d.available_days) as st_available_days
    , str_rev / st_available_days as revpar
    , count(distinct d.property_id) as num_units
from data d
group by 1,2,3
order by 1,2,3
)
