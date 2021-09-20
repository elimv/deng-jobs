{{
    config(
        materialized="table"
    )
}}

-- Load hard bookable nights until month of August 2021--- Load hard bookable nights until month of August 2021
-------------------------------------- Start -------------------------------------------------------------------

WITH get_month_dates AS
(
-- This is to get the recent month start and end date
SELECT DISTINCT d.month_start_date as month_start_date
  , d.month_end_date as month_end_date
  , d.month_end_date as snapshot_date
  FROM prod_repl.core_data_models.dim_date d
  WHERE d.date < '2021-09-01'

  UNION ALL
-- This is to get the previous month start and end date
SELECT DISTINCT d.month_start_date as month_start_date
  , d.month_end_date as month_end_date
  , ADD_MONTHS(last_day(d.date, 'month'),+1) as snapshot_date
  FROM prod_repl.core_data_models.dim_date d
  WHERE d.date < '2021-09-01'
)

, valid_units_edge_case as
(
select distinct inquiry.unit_id
from dim_unit units
right join fact_inquiry_stage inquiry on inquiry.unit_id = units.id
  where units.internal_ref = units.building_ref
)

, unit_date_windows AS
  (
    SELECT DISTINCT
    units.id AS unit_id
    , units.building_ref
    , units.city
    , units.approx_dead_date
    , COALESCE(
      CONVERT_TIMEZONE('UTC', units.timezone, units.bookable_at::timestamp_ntz)::date
      , units.final_guest_ready_date
    ) AS unit_live_date
   , dates.snapshot_date
  FROM prod_repl.cdm_snapshots.dim_unit_snapshots AS units
    join get_month_dates dates on dates.snapshot_date = units.snapshot_date
    AND ( DATE_TRUNC('month',dates.snapshot_date) <= DATE_TRUNC('month',units.approx_dead_date)
        OR dates.snapshot_date = '2020-06-30')
  WHERE units.internal_ref <> units.building_ref or units.id  in (select unit_id from valid_units_edge_case)
    )

//select * from unit_date_windows
//where building_Ref = 'LON - BLOO31';


, get_hold_days AS
  (
    SELECT DISTINCT unit_daily_snapshpts.unit_id
        , units.building_ref
        , TO_DATE(unit_daily_snapshpts.date) as hold_date
        , units.snapshot_date
    from prod_repl.cdm_snapshots.dim_unit_calendar_daily_snapshots unit_daily_snapshpts
    join unit_date_windows units
    on unit_daily_snapshpts.unit_id = units.unit_id
    and TO_DATE(unit_daily_snapshpts.date) between units.unit_live_date and units.approx_dead_date
    and units.snapshot_date = unit_daily_snapshpts.snapshot_date
    WHERE unit_daily_snapshpts.date_status_derived='internal_hold'
    order by unit_daily_snapshpts.unit_id
    , hold_date
)

//select * from get_hold_days
//where building_Ref = 'LON - BLOO31';



, get_building_daily_holds as
  (
    select holds.building_ref
            , holds.hold_date
            , count(*) as daily_hold_units
            , holds.snapshot_date
    from get_hold_days holds
    group by holds.building_ref
            , holds.hold_date
            , holds.snapshot_date
  )

//select * from get_building_daily_holds
//where building_Ref = 'HOU - BLOD1508'
//and snapshot_date = '2021-03-31';

, live_unit_counts as
    (
        select units.building_ref
            , dates.date as live_date
            , count(distinct units.unit_id) as daily_live_units
            , units.snapshot_date
        from unit_date_windows units
        JOIN prod_repl.core_data_models.dim_date dates on TO_DATE(dates.date) >= unit_live_date
      and TO_DATE(dates.date) <= approx_dead_date
        group by units.building_ref
                   , dates.date
                , units.snapshot_date
        order by units.building_ref
            , dates.date
)

//select * from live_unit_counts
//where building_Ref = 'HOU - BLOD1508';
//

, building_monthly_live_units as
    (
        select lives.building_ref
            , date_trunc('month',lives.live_date) as month_start_date
            , lives.snapshot_date
            , sum(lives.daily_live_units) as monthly_live_nights
        from live_unit_counts lives
        group by lives.building_ref
                , month_start_date
                , lives.snapshot_date
        order by lives.building_ref
                , month_start_date
                , lives.snapshot_date
)

//select * from building_monthly_live_units
//where building_Ref = 'HOU - BLOD1508';
//
, get_full_building_holds as
    (
        SELECT holds.building_ref
              , holds.hold_date
              , lives.daily_live_units as live_unit_count
              , holds.daily_hold_units as hold_unit_count
              , holds.snapshot_date
        from live_unit_counts lives
        join get_building_daily_holds holds
            on lives.building_ref = holds.building_ref
        and holds.hold_date =  lives.live_date
        and lives.daily_live_units = holds.daily_hold_units
        and holds.snapshot_date = lives.snapshot_date
        order by lives.live_date
                , holds.hold_date
)

//select * from get_full_building_holds
//where building_Ref = 'HOU - BLOD1508';

, hold_date_groups AS
  (
    SELECT
      ROW_NUMBER() OVER (partition by building_holds.building_ref, building_holds.snapshot_date ORDER BY  building_holds.hold_date) AS rn
      , dateadd(day, -ROW_NUMBER() OVER (partition by building_holds.building_ref, building_holds.snapshot_date
                                         ORDER BY building_holds.hold_date), building_holds.hold_date) AS group_date
      , building_holds.hold_date
      , building_holds.building_ref
      , building_holds.snapshot_date
    FROM get_full_building_holds building_holds
  )

//select * from hold_date_groups
//where building_Ref = 'HOU - BLOD1508'
//order by hold_date;

, building_hold_details AS
(
    SELECT
         groups.building_ref
        , groups.snapshot_date
        , COUNT(*) AS consecutiveholddays
        , MIN(groups.hold_date) AS minDate
        , MAX(groups.hold_date) AS maxDate
    FROM hold_date_groups groups
    GROUP BY groups.building_ref
            , groups.snapshot_date
            , groups.group_date
    HAVING COUNT(*) >= 30
    ORDER BY building_ref
     ,consecutiveholddays DESC
)

//select * from building_hold_details
//where building_Ref = 'HOU - BLOD1508'
//order by 2,3;
//
, city_for_building AS

(
    SELECT
        DISTINCT units.building_ref
        , units.city
        FROM prod_repl.core_data_models.dim_unit units
)

, building_monthly_holds as
    (
        select groups.building_ref
        , DATE_TRUNC('month', groups.hold_date) as month_start_date
        , holds.snapshot_date
        , (count(distinct groups.hold_date) * avg(lives.daily_live_units))::int as hold_days
        , avg(lives.daily_live_units)::int as live_units
        from hold_date_groups groups
        join building_hold_details holds
            on groups.building_ref = holds.building_ref
            and groups.hold_date >= holds.minDate
            and groups.hold_date <= holds.maxDate
            and groups.snapshot_date = holds.snapshot_date
        join live_unit_counts lives
            on groups.building_ref = lives.building_ref
            and groups.hold_date = lives.live_date
            and groups.snapshot_date = lives.snapshot_date
            and holds.snapshot_date = lives.snapshot_date
       where month_start_date <= DATE_TRUNC('month', current_date())
        group by groups.building_ref
              , month_start_date
              , holds.snapshot_date

)

SELECT
    holds.building_ref
  , city.city
  , holds.hold_days AS hold_nights
  , lives.monthly_live_nights AS live_nights
  , (lives.monthly_live_nights - holds.hold_days) AS bookable_nights
  , holds.month_start_date
  , dates.month_end_date
  , holds.snapshot_date as as_at_date
FROM building_monthly_holds AS holds
     LEFT JOIN city_for_building AS city on holds.building_ref = city.building_ref
     JOIN get_month_dates dates on dates.month_start_date = holds.month_start_date
      and dates.snapshot_date = holds.snapshot_date
      join building_monthly_live_units lives on holds.building_ref = lives.building_ref
      and lives.month_start_date = holds.month_start_date
      where holds.building_Ref = 'HOU - BLOD1508'
order by 1,6,8;

-------------------------------------- End -------------------------------------------------------------------