with promos as (
SELECT
  i.id,
  max(p.filter_key) as promo_type,
  count(distinct p.filter_key) as total_promos
FROM "PROD_REPL"."FLATBOOK"."INQUIRIES" i
JOIN "PROD_REPL"."FLATBOOK"."UNITS" u ON i.unit_id = u.id
JOIN "PROD_REPL"."FLATBOOK"."BUILDINGS" b ON u.building_id = b.id
JOIN "PROD_REPL"."FLATBOOK"."PROMO_APPLIED_OFFERS" po ON i.id = po.applied_to_id
JOIN "PROD_REPL"."FLATBOOK"."PROMO_OFFERS" p ON po.promo_offer_id = p.id
WHERE date_trunc('day',i.check_out_dt)::date >= dateadd('day',-5,current_date)
GROUP BY 1
),

revenue as (
SELECT
    date_status_id as inquiry_id,
    sum(room_rev) total_rev_usd,
    sum(net_rev) str_net_usd
FROM "PROD_REPL"."CORE_DATA_MODELS"."AGG_UNIT_ECONOMICS_DAILY" d
WHERE date_status in ('booked') and date_trunc('day',d.date)::date >= dateadd('day',-5,current_date)
GROUP BY 1
),

internal_holds as (
SELECT
  unit_id,
  city,
  start_at,
  end_at,
  i.notes,
  i.created_at
FROM "PROD_REPL"."DASHBOARDS"."INTERNAL_HOLDS" i
JOIN "PROD_REPL"."FLATBOOK"."UNITS" u on i.unit_id = u.id
JOIN "PROD_REPL"."FLATBOOK"."BUILDINGS" b on u.building_id = b.id
WHERE i.ih_type = 'Guest hold (STR)'
  and i.ih_category = 'Booking'
  and i.notes not like '%employee%'
  and i.notes not like '%relo%'
  and i.notes not like '%return%'
  and i.notes not like '%double%'
  and i.notes not like '%Double%'
  and i.notes not like '%lease%'
  and i.notes not like '%test%'
  and i.notes not like '%extension%'
  and i.state = 'live'
  and (date_trunc('day',i.start_at)::date >= dateadd('day',-180,current_date))
)

SELECT
    'X' as action,
    i.id as res_stay_id,
    current_timestamp as extract_dttm,
    date_trunc('day',current_date) as extract_asof_dt,
    'SD' as data_prov_cd,
    'DW' as system_cd,
    b.id as prop_cd,
    i.check_in_dt as checkin_dt,
    i.check_out_dt as checkout_dt,
    (case when i.booked_at is null then date_trunc('day',i.inquiry_dt)::date else date_trunc('day',i.booked_at)::date end) as bkg_dt,
    (case when (case when id.cancelled_date is not null then date_trunc('day',id.cancelled_date)::date when id.final_net_price < 0 then date_trunc('day',i.check_in_dt)::date when m.type is not null then date_trunc('day',m.updated_at)::date when i.state = 'dead' then date_trunc('day',i.updated_at)::date else null end) > i.check_in_dt then i.check_in_dt else (case when id.cancelled_date is not null then date_trunc('day',id.cancelled_date)::date when id.final_net_price < 0 then date_trunc('day',i.check_in_dt)::date when m.type is not null then date_trunc('day',m.updated_at)::date when i.state = 'dead' then date_trunc('day',i.updated_at)::date else null end) end) as canc_dt,
    '1' as rooms_num,
    i.guest_nb as guests_num,
    (case when id.final_currency is null then 'USD' else id.final_currency end) as currency_cd,
    (case
      when id.cancelled_date is not null and datediff(day,i.check_in_dt::date,i.check_out_dt::date)  = 0 then id.quote_price
      when id.cancelled_date is not null then round(id.quote_price/datediff(day,i.check_in_dt::date,i.check_out_dt::date),2)
      when id.cancelled_date is null and datediff(day,i.check_in_dt::date,i.check_out_dt::date)  = 0 then r.str_net_usd
      else round(r.str_net_usd/datediff(day,i.check_in_dt::date,i.check_out_dt::date),2) end) as rt_amt,
    (case when id.cancelled_date is not null then id.quote_price else r.str_net_usd end) as total_rev_amt,
    (case when id.cleaning_fee <0 then 0 else id.cleaning_fee end) as cleaning_fee,
    i.unit_id as room_type_code,
    'N' as loyalty_ind,
    '' as pos_postal_cd,
    '' as pos_city_nm,
    '' as pos_state_cd,
    '' as pos_ctry_cd,
    '' as iata_cd,
    '' as rate_plan,
    (case when (h.notes is not null or i.guest_nb >=6) then 'Y' else 'N' end) as blocked_ind,
    (case when (i.guest_nb >=6 or h.notes is not null) then 'Group'
          when p.id is not null and p.promo_type = 'member_pricing' then 'Member Discount'
          when p.id is not null and p.promo_type != 'member_pricing' then 'Promotion Applied'
          when u.corporate_sales_booking = 'TRUE' then 'Sales - Long-Term Rental'
     else 'Retail' end) as mkt_segment_code,
    (case when p.id is not null and p.promo_type != 'member_pricing' and p.total_promos >1 then 'Member Discount' else null end) as mkt_category_code,
    (case when id.site = 'Flatbook' then 'Sonder Phone Reservation' when id.site = 'Flatbook Website' then 'Employee/In-Person Reservation' else id.site end) as bkg_source_code,
    '' as room_share_id,
    (case when id.final_net_price < 0 or m.type = 'Booking::Modifications::Relocation' then 'relocated'
          when i.state in ('inquiry', 'on_hold') then 'booked'
          when i.check_out_dt < current_date and i.state = 'booked' then 'complete'
          when i.status in ('guest cancelled','flatbook cancelled') or i.state = 'dead' then 'canceled'
     else i.state end) as reservation_status
FROM "PROD_REPL"."FLATBOOK"."INQUIRIES" i
JOIN "PROD_REPL"."DASHBOARDS"."INQUIRIES_DERIVED" id ON i.id = id.id
JOIN "PROD_REPL"."CORE_DATA_MODELS"."AGG_UNIT_ECONOMICS_DAILY" d ON i.unit_id = d.unit_id and i.check_in_dt = d.date and d.date_status != 'Employee'
JOIN "PROD_REPL"."FLATBOOK"."UNITS" u ON i.unit_id = u.id
JOIN "PROD_REPL"."FLATBOOK"."BUILDINGS" b ON u.building_id = b.id
JOIN "PROD_REPL"."FLATBOOK"."CITIES" c ON b.city_id = c.id
LEFT JOIN "PROD_REPL"."FLATBOOK"."BOOKING_MODIFICATIONS" m ON i.id = m.source_inquiry_id and m.type = 'Booking::Modifications::Relocation'
LEFT JOIN revenue r ON i.id = r.inquiry_id
LEFT JOIN promos p ON i.id = p.id
LEFT JOIN internal_holds h ON u.id = h.unit_id and date_trunc('day',h.start_at)::date = date_trunc('day',i.check_in_dt)::date and date_trunc('day',h.end_at)::date = date_trunc('day',i.check_out_dt)::date
WHERE date_trunc('day',i.check_out_dt)::date >= dateadd(day,-5,current_date) and i.booked_at is not null
ORDER BY 2
