insert into prod_repl.dashboards.calendar_snapshots (
select distinct ph.price_dt as target_date
    , ph.unit_id
    , ph.life_status as unit_status
    , coalesce(u_ce.rate, 1) * 1.0 * ph.price as internal_price_usd
    , coalesce(ph.block_type, 'available') as block_status
    , case when le_rev.id is not null then le_rev.subcategory
        when li.id is not null then 'lease' end
        as block_subcategory
    , ph.object_id as block_object_id
    , coalesce(i.check_in_dt, li.start_dt, cast(ih.start_at as date))
        as block_start_dt
    , coalesce(i.check_out_dt, li.end_dt, cast(ih.end_at as date))
        as block_end_dt
    , coalesce(i.created_at, li.created_at, ih.created_at)::TIMESTAMP_NTZ(9) as
        block_created_at
    , coalesce(i.updated_at, li.updated_at, ih.updated_at)::TIMESTAMP_NTZ(9) as
        block_updated_at
    , coalesce(i.state, li.state, ih.state)
        as block_state
    , coalesce(
        coalesce(le_rev_ce.rate, 1) * 1.0 * le_rev.amount,
        coalesce(u_ce.rate, 1) * 1.0 * li.rent_paid / 30.5
        ) as daily_revenue_usd
    , coalesce(le_com_ce.rate, 1) * 1.0 * le_com.amount
        as channel_commission_usd
    , rs.name as rental_site
    , ph.recorded_date as snapshot_date
from dashboards.price_histories ph -- historical prices for our units
    join dashboards.units_derived u
        on u.id = ph.unit_id
    left join prod_repl.flatbook.inquiries i
        on ph.block_type = 'inquiries'
        and i.id = ph.object_id
    left join prod_repl.flatbook.lease_inquiries li
        on ph.block_type = 'lease_inquiries'
        and li.id = ph.object_id
    left join prod_repl.utils.currency_exchange u_ce -- currency exchange rate according to units native
            on u_ce.dt = ph.recorded_date
            and u_ce.base = u.currency
            and u_ce.target = 'USD'
    left join prod_repl.flatbook.internal_holds ih
        on ph.block_type = 'internal_holds'
        and ih.id = ph.object_id
    left join prod_repl.flatbook.rental_sites rs -- rental site of our lease inquiries
        on rs.id = i.rental_site_id
    left join (
        select *
        from prod_repl.flatbook.let_entries
        where subcategory in ('short term', 'corporate')
        ) le_rev -- revenues from let_entries
        on le_rev.inquiry_id = i.id
        and le_rev."DATE" = ph.price_dt
    left join prod_repl.utils.currency_exchange le_rev_ce -- currency exchange for the let entries table
            on le_rev_ce.dt = ph.price_dt
            and le_rev_ce.base = le_rev.currency
            and le_rev_ce.target = 'USD'
    left join (
        select *
        from prod_repl.flatbook.let_entries
        where subcategory = 'channel commission'
        ) le_com -- channel commissions from the let entries table
        on le_com.inquiry_id = i.id
        and le_com."DATE" = ph.price_dt
    left join prod_repl.utils.currency_exchange le_com_ce -- currency exchange for channel commission
            on le_com_ce.dt = ph.recorded_date
            and le_com_ce.base = le_com.currency
            and le_com_ce.target = 'USD'
    where ph.recorded_date = to_date('{YYYYMMDD}', 'YYYYMMDD'))
