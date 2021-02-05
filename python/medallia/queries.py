guest_query = """
with countries as (
  select
    distinct account_id,
    last_value(c.name) ignore nulls over (
      partition by account_id
      order by
        created_at
    ) as country
  from
    flatbook_public.accounts_phone_numbers
    left join netsuite.countries c on c.short_name = country_name
),
previous_bookings as (
  with x as (
    select
      parent_inquiry_id,
      guest_account_id,
      min(i.booked_at) as min_booked_at
    from
      core_data_models.fact_inquiry i
      left join core_data_models.fact_inquiry_adjustment a on a.inquiry_id = i.inquiry_id
      and a.table_source = i.table_source
    where
      i.state_derived = 'booked'
    group by
      1,
      2
  )
  select
    parent_inquiry_id,
    min_booked_at,
    rank() over (
      partition by guest_account_id
      order by
        min_booked_at
    ) as booking_order
  from
    x
)
select
  i.inquiry_id,
  a.first_name,
  a.last_name,
  a.email,
  i.check_in_dt,
  i.check_out_dt,
  u.building_id,
  inq.confirmation_code,
  i.unit_id,
  a.phone,
  i.state as reservation_status,
  a.trust_and_safety_state,
  i.rental_site_name as channel,
  c.country as country_of_origin,
  datediff(
    'year', date_of_birth, i.booked_at
  ) as age,
  case when a.marketing_opt_in then true else false end as marketing_opt_in,
  i.inquiry_type,
  case when pb.booking_order > 1 then true else false end as repeat_guest,
  pb.booking_order - 1 as previous_bookings
from
  core_data_models.fact_inquiry i
  left join flatbook.accounts a on a.id = i.guest_account_id
  left join core_data_models.dim_unit u on u.id = i.unit_id
  left join flatbook.inquiries inq on inq.id = i.inquiry_id
  and i.table_source = 'inquiries'
  left join countries c on c.account_id = a.id
  left join core_data_models.fact_inquiry_adjustment adj on adj.inquiry_id = i.inquiry_id
  left join previous_bookings pb on pb.parent_inquiry_id = adj.parent_inquiry_id
where
  i.table_source = 'inquiries'
  and i.check_out_dt = dateadd('day', -1, current_date)
  and i.state = 'booked'
"""

sonder_units_query = """
"""

airdna_query = """
"""
