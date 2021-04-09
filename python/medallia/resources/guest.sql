--country of origin data
with countries as (
    select distinct account_id
    , last_value(c.name) ignore nulls over (partition by account_id order by created_at) as country
    from flatbook.accounts_phone_numbers
    left join netsuite.countries c on c.short_name = country_name
)

-- used later to derive # of previous bookings & repeat guests, also grabs max_check_out to account for relos
, previous_bookings as (
      with x as (
          select parent_inquiry_id
        , guest_account_id
         , i.inquiry_id
        , i.booked_at
        , i.check_out_dt
        , min(i.booked_at) over (partition by parent_inquiry_id) as min_booked_at
        , max(i.check_out_dt) over (partition by parent_inquiry_id) as max_check_out
        from core_data_models.fact_inquiry i
        left join core_data_models.fact_inquiry_adjustment a on a.inquiry_id = i.inquiry_id and a.table_source = i.table_source
        where i.state = 'booked'
        and guest_account_id is not null
    )
    select distinct parent_inquiry_id
    , min_booked_at
    , max_check_out
    , guest_account_id
    , inquiry_id
    , dense_rank() over (partition by guest_account_id order by min_booked_at) as booking_order
        --used to dedupe later
    , row_number() over (partition by parent_inquiry_id order by booked_at desc) as child_inquiry_order
    from x
    where check_out_dt = max_check_out
)

, ts_check as  (
    select id,inquiry_id,result as ts_check_result
    from flatbook.tas_risk_reports
    where _fivetran_deleted = FALSE
    qualify row_number() over (partition by inquiry_id order by updated_at::date desc) = 1
)

select i.inquiry_id
    , a.first_name
    , a.last_name
    , a.email
    , i.check_in_dt
    , i.check_out_dt
    , u.building_id
    , inq.confirmation_code
    , i.unit_id
    , u.internal_ref
    , a.phone
    , i.state as reservation_status
    , a.trust_and_safety_state
    , i.rental_site_name as channel
    , c.country as country_of_origin
    , datediff('year', date_of_birth, i.booked_at) as age
    , case when a.marketing_opt_in then true else false end as marketing_opt_in
    , i.inquiry_type
    , case when pb.booking_order > 1 then true else false end as repeat_guest
    , pb.booking_order - 1 as previous_bookings
    , ts_check_result
from core_data_models.fact_inquiry i
    left join flatbook.accounts a on a.id = i.guest_account_id
    left join core_data_models.dim_unit u on u.id = i.unit_id
    left join flatbook.inquiries inq on inq.id = i.inquiry_id and i.table_source = 'inquiries'
    left join countries c on c.account_id = a.id
    left join core_data_models.fact_inquiry_adjustment adj on adj.inquiry_id = i.inquiry_id
    left join previous_bookings pb on pb.inquiry_id = adj.inquiry_id
    left join ts_check ts on ts.inquiry_id = i.inquiry_id
where i.table_source = 'inquiries'
    and i.check_out_dt = dateadd('day', -1, current_date)
    and i.inquiry_type in ('GuestInquiry')
    and (a.trust_and_safety_state not in ('blacklisted', 'rejected')
            or a.trust_and_safety_state is null)
    and a.email not like '%sonder.com%'
    and i.guest_account_id is not null
    and i.rental_site_name <> 'Airbnb'
    and i.state = 'booked'
    and pb.child_inquiry_order = 1

