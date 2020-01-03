{{
config(
materialized='incremental'
)
}}

WITH max_date AS (
		SELECT max(availability_end_dt) FROM prod_repl.flatbook.units
	)
SELECT
	  d.date
	, u.id as unit_id
	, COALESCE (
	      CASE
			WHEN ((d.date >= i.check_in_dt) AND (d.date < i.check_out_dt)) and coalesce(i.type,'') = '' and u.corporate_sales_booking = FALSE THEN 'st_booked'
      WHEN ((d.date >= i.check_in_dt) AND (d.date < i.check_out_dt)) and coalesce(i.type,'') = '' and u.corporate_sales_booking = TRUE THEN 'lt_booked'
			WHEN ((d.date >= i.check_in_dt) AND (d.date < i.check_out_dt)) and coalesce(i.type,'') = 'PartnerInquiry' THEN 'Partner'
			WHEN ((d.date >= i.check_in_dt) AND (d.date < i.check_out_dt)) and coalesce(i.type,'') = 'EmployeeInquiry' THEN 'Employee'
			WHEN ((d.date >= i.check_in_dt) AND (d.date < i.check_out_dt)) and coalesce(i.type,'') = 'CorporateInquiry' THEN 'lt_booked' END
	    , li.status
	    , ih.status
	    , CASE WHEN d.date BETWEEN u.bookable_at AND LEAST(COALESCE(dead_date,'3000-01-01'::date),availability_end_dt) THEN 'available_days' END
	  ) date_status
	, COALESCE (
	    CASE WHEN ((d.date >= i.check_in_dt) AND (d.date < i.check_out_dt)) THEN i.id END
	  ,   li.id
	  , ih.id
	  ) date_status_id
	, count(CASE WHEN (ih.status::varchar IS NULL) AND (li.status::varchar IS NULL) AND (d.date >= u.bookable_at::date) THEN d.date END) over (partition by u.id order by d.date) as days_on_str
  , to_date('{{ (modules.datetime.datetime.now() - modules.datetime.timedelta(days=1)).strftime("%Y%m%d")}}', 'YYYYMMDD') as snapshot_date
  , COALESCE (
        CASE
      WHEN ((d.date >= i.check_in_dt) AND (d.date < i.check_out_dt)) and coalesce(i.type,'') = '' THEN 'st_booked'
      WHEN ((d.date >= i.check_in_dt) AND (d.date < i.check_out_dt)) and coalesce(i.type,'') = '' THEN 'lt_booked'
      WHEN ((d.date >= i.check_in_dt) AND (d.date < i.check_out_dt)) and coalesce(i.type,'') = 'PartnerInquiry' THEN 'Partner'
      WHEN ((d.date >= i.check_in_dt) AND (d.date < i.check_out_dt)) and coalesce(i.type,'') = 'EmployeeInquiry' THEN 'Employee'
      WHEN ((d.date >= i.check_in_dt) AND (d.date < i.check_out_dt)) and coalesce(i.type,'') = 'CorporateInquiry' THEN 'lt_booked' END
      , li.status
      , ih.status
      , CASE WHEN d.date BETWEEN u.bookable_at AND LEAST(COALESCE(dead_date,'3000-01-01'::date),availability_end_dt) THEN 'available_days' END
    ) date_status_old
FROM prod_repl.flatbook.dates d
	CROSS JOIN max_date
	CROSS JOIN (SELECT
		id
 , convert_timezone(timezone, 'UTC',bookable_at::timestamp_ntz)::date as bookable_at
 , br_count
 , source_id
 , life_status
 , currency
 , convert_timezone(timezone,'UTC', availability_start_dt::timestamp_ntz)::date as availability_start_dt
 , convert_timezone(timezone, 'UTC', availability_end_dt::timestamp_ntz)::date as availability_end_dt
 , city_id
 , convert_timezone( timezone, 'UTC', final_guest_ready_dt::timestamp_ntz)::date as final_guest_ready_dt
 , corporate_sales_booking
	  FROM prod_repl.flatbook.units) u
  LEFT JOIN (
    select auditable_id, max(audits.created_at::date) dead_date
    from prod_repl.flatbook.audits
    left join prod_repl.flatbook.units u on u.id = auditable_id
      where auditable_type = 'Unit' and audited_changes like '%%dead%%'
      and u.life_status = 'dead'
    group by 1) a on a.auditable_id = u.id
  LEFT JOIN (
    SELECT
      i.id
    , unit_id
    , type
    , check_in_dt::timestamp_ntz::date as check_in_dt
    , check_out_dt::timestamp_ntz::date as check_out_dt
    FROM prod_repl.flatbook.inquiries i
      LEFT JOIN prod_repl.flatbook.units u on u.id = i.unit_id
    WHERE i.state = 'booked'
  ) i on i.unit_id = u.id and ((d.date >= i.check_in_dt) AND (d.date < i.check_out_dt))
  LEFT JOIN (
    SELECT
    'lt_booked'::varchar as status
    , *
    FROM prod_repl.flatbook.lease_inquiries
    WHERE state in ('completed','rented')
  ) li on li.unit_id = u.id and d.date >= li.start_dt AND d.date < li.end_dt
  LEFT JOIN (
    SELECT
    'internal_hold'::varchar as status
    , ih.id
    , ih.unit_id
    , convert_timezone(timezone, 'UTC', start_at::timestamp_ntz)::date as start_at
    , convert_timezone(timezone, 'UTC', end_at::timestamp_ntz)::date as end_at
    , ih.state
    , ih.internal_hold_type_id
    , iht.name
    FROM prod_repl.flatbook.internal_holds ih
      LEFT JOIN prod_repl.flatbook.units u on u.id = ih.unit_id
      LEFT JOIN prod_repl.flatbook.internal_hold_types iht on iht.id = ih.internal_hold_type_id
    WHERE ih.state = 'live' and ih.internal_hold_type_id <> 5
  ) ih on ih.unit_id = u.id and ((d.date >= ih.start_at) AND (d.date <= (ih.end_at - 1)))
WHERE d.date BETWEEN '2013-01-01' AND '2035-12-31'
ORDER BY 2,1
