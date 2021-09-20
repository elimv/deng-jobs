{{
    config(
        materialized="table"
    )
}}


WITH month_dates AS
(
    SELECT DISTINCT
        month_start_date
    FROM prod_repl.core_data_models.dim_date
    ORDER BY month_start_date
)

, unit_date_windows AS
  (
    SELECT
        units.id AS unit_id
        , building_ref
        , city
        , units.approx_dead_date
        , COALESCE(units.bookable_at,units.final_guest_ready_date) AS first_available_day
        , LEAST(CURRENT_DATE(), DATEADD('day', -1, units.approx_dead_date)) AS most_recent_available_day
    FROM prod_repl.core_data_models.dim_unit AS units
    WHERE internal_ref <> building_ref
)


, get_hold_days AS
  (
    SELECT DISTINCT d.unit_id
        ,u.building_ref
        ,TO_DATE(d.date) as hold_date
    from prod_repl.core_data_models.dim_unit_calendar_daily d
    join unit_date_windows u
    on d.unit_id = u.unit_id
    and TO_DATE(d.date) between first_available_day and approx_dead_date
    WHERE date_status_derived='internal_hold'
    order by d.unit_id, hold_date
)


, get_building_daily_holds as
  (
    select building_ref
            ,hold_date
            ,count(1) as daily_hold_units
    from get_hold_days
    group by building_ref
            ,hold_date

)

, live_unit_counts as
    (
        select u.building_ref
            , d.date
            , count(distinct unit_id) as live_units
        from unit_date_windows u
        JOIN prod_repl.core_data_models.dim_date d on TO_DATE(d.date) >= first_available_day
      and TO_DATE(d.date) <= approx_dead_date
        group by u.building_ref
                , d.date
        order by building_ref
                , d.date
)

, get_full_building_holds as
    (
        SELECT hold.building_ref
              ,hold.hold_date
              ,live.live_units as live_unit_count
              ,hold.daily_hold_units as hold_unit_count
        from live_unit_counts live
        join get_building_daily_holds hold
            on live.building_ref = hold.building_ref
        and hold.hold_date =  live.date
        and live_units=daily_hold_units
        order by live.date,hold_date
)


, groups AS
  (
    SELECT
      ROW_NUMBER() OVER (partition by building_ref ORDER BY hold_date) AS rn
      ,dateadd(day, -ROW_NUMBER() OVER (partition by building_ref  ORDER BY hold_date), hold_date) AS grp
      ,hold_date
      ,building_ref
    FROM get_full_building_holds
  )

, building_hold_details AS
(
    SELECT
         building_ref
        ,COUNT(*) AS consecutiveholddays
        ,MIN(hold_date) AS minDate
        ,MAX(hold_date) AS maxDate
    FROM groups
    GROUP BY building_ref, grp
    HAVING COUNT(*) >= 30
    ORDER BY 1 ,2 DESC
)

, city_for_building AS

(
    SELECT
        DISTINCT building_ref
        , city
        FROM prod_repl.core_data_models.dim_unit
)

SELECT
    b.building_ref
  , c.city
  , b.consecutiveholddays AS consecutive_hold_nights
  , b.minDate AS hold_start_date
  , b.maxDate AS hold_end_date
FROM building_hold_details AS b
     LEFT JOIN city_for_building AS c
     ON b.building_ref = c.building_ref