{{
    config(
        materialized="table",
        schema = "staging"
    )
}}

--TO-DO: cte inquiry_nest has 35 nesting levels as workaround for Snowflake recursive iteration feature
--inquiries have max 3 levels of nesting as of 2020-04-23 (inquiry nesting - child can be parent of another inquiry)
--CTE Requirement: parent_inquiry_id and ALL its resulting child inquiries
with inquiry_nest as
(
SELECT
  coalesce(c35.referring_inquiry_id, p35.referring_inquiry_id, p35.id) as parent_inquiry_id,
  p35.id as inquiry_id,
  p35.created_at
FROM
(
  SELECT
    coalesce(c34.referring_inquiry_id, p34.referring_inquiry_id, p34.id) as referring_inquiry_id,
    p34.id,  p34.created_at
  FROM
  (
    SELECT
      coalesce(c33.referring_inquiry_id, p33.referring_inquiry_id, p33.id) as referring_inquiry_id,
      p33.id,  p33.created_at
    FROM
    (
      SELECT
        coalesce(c32.referring_inquiry_id, p32.referring_inquiry_id, p32.id) as referring_inquiry_id,
        p32.id,  p32.created_at
      FROM
      (
        SELECT
          coalesce(c31.referring_inquiry_id, p31.referring_inquiry_id, p31.id) as referring_inquiry_id,
          p31.id,  p31.created_at
        FROM
        (
          SELECT
            coalesce(c30.referring_inquiry_id, p30.referring_inquiry_id, p30.id) as referring_inquiry_id,
            p30.id,  p30.created_at
          FROM
          (
            SELECT
              coalesce(c29.referring_inquiry_id, p29.referring_inquiry_id, p29.id) as referring_inquiry_id,
              p29.id,  p29.created_at
            FROM
            (
              SELECT
                coalesce(c28.referring_inquiry_id, p28.referring_inquiry_id, p28.id) as referring_inquiry_id,
                p28.id,  p28.created_at
              FROM
              (
                SELECT
                  coalesce(c27.referring_inquiry_id, p27.referring_inquiry_id, p27.id) as referring_inquiry_id,
                  p27.id,  p27.created_at
                FROM
                (
                  SELECT
                    coalesce(c26.referring_inquiry_id, p26.referring_inquiry_id, p26.id) as referring_inquiry_id,
                    p26.id,  p26.created_at
                  FROM
                  (
                    SELECT
                      coalesce(c25.referring_inquiry_id, p25.referring_inquiry_id, p25.id) as referring_inquiry_id,
                      p25.id,  p25.created_at
                    FROM
                    (
                      SELECT
                        coalesce(c24.referring_inquiry_id, p24.referring_inquiry_id, p24.id) as referring_inquiry_id,
                        p24.id,  p24.created_at
                      FROM
                      (
                        SELECT
                          coalesce(c23.referring_inquiry_id, p23.referring_inquiry_id, p23.id) as referring_inquiry_id,
                          p23.id,  p23.created_at
                        FROM
                        (
                          SELECT
                            coalesce(c22.referring_inquiry_id, p22.referring_inquiry_id, p22.id) as referring_inquiry_id,
                            p22.id,  p22.created_at
                          FROM
                          (
                            SELECT
                              coalesce(c21.referring_inquiry_id, p21.referring_inquiry_id, p21.id) as referring_inquiry_id,
                              p21.id,  p21.created_at
                            FROM
                            (
                              SELECT
                                coalesce(c20.referring_inquiry_id, p20.referring_inquiry_id, p20.id) as referring_inquiry_id,
                                p20.id,  p20.created_at
                              FROM
                              (
                                SELECT
                                  coalesce(c19.referring_inquiry_id, p19.referring_inquiry_id, p19.id) as referring_inquiry_id,
                                  p19.id,  p19.created_at
                                FROM
                                (
                                  SELECT
                                    coalesce(c18.referring_inquiry_id, p18.referring_inquiry_id, p18.id) as referring_inquiry_id,
                                    p18.id,  p18.created_at
                                  FROM
                                  (
                                    SELECT
                                      coalesce(c17.referring_inquiry_id, p17.referring_inquiry_id, p17.id) as referring_inquiry_id,
                                      p17.id,  p17.created_at
                                    FROM
                                    (
                                      SELECT
                                        coalesce(c16.referring_inquiry_id, p16.referring_inquiry_id, p16.id) as referring_inquiry_id,
                                        p16.id,  p16.created_at
                                      FROM
                                      (
                                        SELECT
                                          coalesce(c15.referring_inquiry_id, p15.referring_inquiry_id, p15.id) as referring_inquiry_id,
                                          p15.id,  p15.created_at
                                        FROM
                                        (
                                          SELECT
                                            coalesce(c14.referring_inquiry_id, p14.referring_inquiry_id, p14.id) as referring_inquiry_id,
                                            p14.id,  p14.created_at
                                          FROM
                                          (
                                            SELECT
                                              coalesce(c13.referring_inquiry_id, p13.referring_inquiry_id, p13.id) as referring_inquiry_id,
                                              p13.id,  p13.created_at
                                            FROM
                                            (
                                              SELECT
                                                coalesce(c12.referring_inquiry_id, p12.referring_inquiry_id, p12.id) as referring_inquiry_id,
                                                p12.id,  p12.created_at
                                              FROM
                                              (
                                                SELECT
                                                  coalesce(c11.referring_inquiry_id, p11.referring_inquiry_id, p11.id) as referring_inquiry_id,
                                                  p11.id,  p11.created_at
                                                FROM
                                                (
                                                  SELECT
                                                    coalesce(c10.referring_inquiry_id, p10.referring_inquiry_id, p10.id) as referring_inquiry_id,
                                                    p10.id,  p10.created_at
                                                  FROM
                                                  (
                                                    SELECT
                                                      coalesce(c9.referring_inquiry_id, p9.referring_inquiry_id, p9.id) as referring_inquiry_id,
                                                      p9.id,  p9.created_at
                                                    FROM
                                                    (
                                                      SELECT
                                                        coalesce(c8.referring_inquiry_id, p8.referring_inquiry_id, p8.id) as referring_inquiry_id,
                                                        p8.id,  p8.created_at
                                                      FROM
                                                      (
                                                        SELECT
                                                          coalesce(c7.referring_inquiry_id, p7.referring_inquiry_id, p7.id) as referring_inquiry_id,
                                                          p7.id,  p7.created_at
                                                        FROM
                                                        (
                                                          SELECT
                                                            coalesce(c6.referring_inquiry_id, p6.referring_inquiry_id, p6.id) as referring_inquiry_id,
                                                            p6.id,  p6.created_at
                                                          FROM
                                                          (
                                                            SELECT
                                                              coalesce(c5.referring_inquiry_id, p5.referring_inquiry_id, p5.id) as referring_inquiry_id,
                                                              p5.id,  p5.created_at
                                                            FROM
                                                            (
                                                              SELECT
                                                                coalesce(c4.referring_inquiry_id, p4.referring_inquiry_id, p4.id) as referring_inquiry_id,
                                                                p4.id,  p4.created_at
                                                              FROM
                                                              (
                                                                SELECT
                                                                  coalesce(c3.referring_inquiry_id, p3.referring_inquiry_id, p3.id) as referring_inquiry_id,
                                                                  p3.id,  p3.created_at
                                                                FROM
                                                                (
                                                                  SELECT
                                                                    coalesce(c2.referring_inquiry_id, p2.referring_inquiry_id, p2.id) as referring_inquiry_id,
                                                                    p2.id,  p2.created_at
                                                                  FROM
                                                                  (
                                                                    SELECT
                                                                      coalesce(c1.referring_inquiry_id, p1.referring_inquiry_id, p1.id) as referring_inquiry_id,
                                                                      p1.id,  p1.created_at
                                                                    FROM
                                                                    (
                                                                      SELECT
                                                                        coalesce(c.referring_inquiry_id, p.referring_inquiry_id, p.id) as referring_inquiry_id,
                                                                        --p.referring_inquiry_id
                                                                        --,c.id, c.created_at
                                                                        p.id,  p.created_at
                                                                      FROM {{source('flatbook', 'inquiries')}} p
                                                                      LEFT JOIN {{source('flatbook', 'inquiries')}} c ON c.id = p.referring_inquiry_id
                                                                      --WHERE p.id in (933167, 933945, 933948, 933951, 932446)
                                                                    ) p1
                                                                    LEFT JOIN {{source('flatbook', 'inquiries')}} c1 ON c1.id = p1.referring_inquiry_id
                                                                  ) p2
                                                                  LEFT JOIN {{source('flatbook', 'inquiries')}} c2 ON c2.id = p2.referring_inquiry_id
                                                                ) p3
                                                                LEFT JOIN {{source('flatbook', 'inquiries')}} c3 ON c3.id = p3.referring_inquiry_id
                                                              ) p4
                                                              LEFT JOIN {{source('flatbook', 'inquiries')}} c4 ON c4.id = p4.referring_inquiry_id
                                                            ) p5
                                                            LEFT JOIN {{source('flatbook', 'inquiries')}} c5 ON c5.id = p5.referring_inquiry_id
                                                          ) p6
                                                          LEFT JOIN {{source('flatbook', 'inquiries')}} c6 ON c6.id = p6.referring_inquiry_id
                                                        ) p7
                                                        LEFT JOIN {{source('flatbook', 'inquiries')}} c7 ON c7.id = p7.referring_inquiry_id
                                                      ) p8
                                                      LEFT JOIN {{source('flatbook', 'inquiries')}} c8 ON c8.id = p8.referring_inquiry_id
                                                    ) p9
                                                    LEFT JOIN {{source('flatbook', 'inquiries')}} c9 ON c9.id = p9.referring_inquiry_id
                                                  ) p10
                                                  LEFT JOIN {{source('flatbook', 'inquiries')}} c10 ON c10.id = p10.referring_inquiry_id
                                                ) p11
                                                LEFT JOIN {{source('flatbook', 'inquiries')}} c11 ON c11.id = p11.referring_inquiry_id
                                              ) p12
                                              LEFT JOIN {{source('flatbook', 'inquiries')}} c12 ON c12.id = p12.referring_inquiry_id
                                            ) p13
                                            LEFT JOIN {{source('flatbook', 'inquiries')}} c13 ON c13.id = p13.referring_inquiry_id
                                          ) p14
                                          LEFT JOIN {{source('flatbook', 'inquiries')}} c14 ON c14.id = p14.referring_inquiry_id
                                        ) p15
                                        LEFT JOIN {{source('flatbook', 'inquiries')}} c15 ON c15.id = p15.referring_inquiry_id
                                      ) p16
                                      LEFT JOIN {{source('flatbook', 'inquiries')}} c16 ON c16.id = p16.referring_inquiry_id
                                    ) p17
                                    LEFT JOIN {{source('flatbook', 'inquiries')}} c17 ON c17.id = p17.referring_inquiry_id
                                  ) p18
                                  LEFT JOIN {{source('flatbook', 'inquiries')}} c18 ON c18.id = p18.referring_inquiry_id
                                ) p19
                                LEFT JOIN {{source('flatbook', 'inquiries')}} c19 ON c19.id = p19.referring_inquiry_id
                              ) p20
                              LEFT JOIN {{source('flatbook', 'inquiries')}} c20 ON c20.id = p20.referring_inquiry_id
                            ) p21
                            LEFT JOIN {{source('flatbook', 'inquiries')}} c21 ON c21.id = p21.referring_inquiry_id
                          ) p22
                          LEFT JOIN {{source('flatbook', 'inquiries')}} c22 ON c22.id = p22.referring_inquiry_id
                        ) p23
                        LEFT JOIN {{source('flatbook', 'inquiries')}} c23 ON c23.id = p23.referring_inquiry_id
                      ) p24
                      LEFT JOIN {{source('flatbook', 'inquiries')}} c24 ON c24.id = p24.referring_inquiry_id
                    ) p25
                    LEFT JOIN {{source('flatbook', 'inquiries')}} c25 ON c25.id = p25.referring_inquiry_id
                  ) p26
                  LEFT JOIN {{source('flatbook', 'inquiries')}} c26 ON c26.id = p26.referring_inquiry_id
                ) p27
                LEFT JOIN {{source('flatbook', 'inquiries')}} c27 ON c27.id = p27.referring_inquiry_id
              ) p28
              LEFT JOIN {{source('flatbook', 'inquiries')}} c28 ON c28.id = p28.referring_inquiry_id
            ) p29
            LEFT JOIN {{source('flatbook', 'inquiries')}} c29 ON c29.id = p29.referring_inquiry_id
          ) p30
          LEFT JOIN {{source('flatbook', 'inquiries')}} c30 ON c30.id = p30.referring_inquiry_id
        ) p31
        LEFT JOIN {{source('flatbook', 'inquiries')}} c31 ON c31.id = p31.referring_inquiry_id
      ) p32
      LEFT JOIN {{source('flatbook', 'inquiries')}} c32 ON c32.id = p32.referring_inquiry_id
    ) p33
    LEFT JOIN {{source('flatbook', 'inquiries')}} c33 ON c33.id = p33.referring_inquiry_id
  ) p34
  LEFT JOIN {{source('flatbook', 'inquiries')}} c34 ON c34.id = p34.referring_inquiry_id
) p35
LEFT JOIN {{source('flatbook', 'inquiries')}} c35 ON c35.id = p35.referring_inquiry_id
),

--ALL inquiries
str_inquiries as
(
SELECT
  i.id as inquiry_id,
  i.status,
  i.unit_id,
  i.check_in_dt,
  i.check_out_dt,
  i.state,
  i.booked_at,
  COALESCE(i.quote_currency,c.currency) as currency_code,
  min(i.created_at) as created_at,
  max(i.updated_at) as updated_at
FROM {{source('flatbook', 'inquiries')}} i
LEFT JOIN {{source('flatbook','units')}} u ON i.unit_id = u.id 
LEFT JOIN {{source('flatbook','cities')}} c ON u.city_id = c.id
WHERE 1=1
-- and referring_inquiry_id in (17921, 13095)
--and  id in (932446, 933167, 933945, 933948, 933951)
GROUP BY 1,2,3,4,5,6,7,8
),

--attributes of parent_inquiry_id as captured in inquiries table
parent_inquiry_attr as
(
SELECT distinct
 p.parent_inquiry_id,
 i.booked_at as parent_inquiry_booked_at,
 i.check_in_dt as parent_inquiry_check_in_dt,
 i.check_out_dt as parent_inquiry_check_out_dt
FROM inquiry_nest p
JOIN str_inquiries i ON p.parent_inquiry_id = i.inquiry_id
),

--derived attributes of parent_inquiry_id based on last child inquiry
relo_inquiry_attr as
(
SELECT
  c.parent_inquiry_id,
  c.inquiry_id,
  s.check_in_dt,
  s.check_out_dt,
  s.booked_at,
  s.created_at,
  s.updated_at,
  s.state,
  s.status,
  s.unit_id,
  s.currency_code
FROM
( SELECT
    parent_inquiry_id,
    max(inquiry_id) as inquiry_id
  FROM inquiry_nest
 --parent_inquiry_id = 17921, 13095 inquiry_id = 17981, 13097
  GROUP BY 1 ) c
LEFT JOIN str_inquiries s ON c.inquiry_id = s.inquiry_id
),

--collate parent_inquiry original attributes and derived attributes
parent_inquiry as
(
SELECT
 i.parent_inquiry_id,
 p.parent_inquiry_booked_at,
 coalesce(p.parent_inquiry_check_in_dt, r.check_in_dt) as parent_inquiry_check_in_dt,
 coalesce(p.parent_inquiry_check_out_dt, r.check_out_dt) as parent_inquiry_check_out_dt,
 i.inquiry_id,
 r.check_in_dt,
 r.check_out_dt,
 r.booked_at,
 r.created_at,
 r.updated_at,
 r.state,
 r.status,
 r.unit_id,
 r.currency_code
FROM inquiry_nest i
LEFT JOIN parent_inquiry_attr p ON i.parent_inquiry_id = p.parent_inquiry_id
LEFT JOIN relo_inquiry_attr r ON i.parent_inquiry_id = r.parent_inquiry_id
),

--consolidate all inquiry details
inquiry_consol as
(
SELECT
 p.parent_inquiry_id,
 p.parent_inquiry_booked_at,
 p.parent_inquiry_check_in_dt,
 p.parent_inquiry_check_out_dt,
 i.inquiry_id,
 i.currency_code,
 i.booked_at,
 i.check_in_dt,
 i.check_out_dt,
 count(case when i.state='booked' then 1 end) over (partition by p.parent_inquiry_id) > 0 AS has_booked_inquiry,
 case when has_booked_inquiry then min(case when i.state='booked' then i.check_in_dt end) over (partition by p.parent_inquiry_id)
      else least(p.check_in_dt, min(i.check_in_dt) over (partition by p.parent_inquiry_id order by i.created_at asc)) end as final_check_in_dt,
  case when has_booked_inquiry then max(case when i.state='booked' then i.check_out_dt end) over (partition by p.parent_inquiry_id)
      else greatest(p.check_out_dt, max(i.check_out_dt) over (partition by p.parent_inquiry_id )) end as final_check_out_dt,
 p.booked_at as final_booked_at,
 row_number() over (partition by p.parent_inquiry_id order by i.created_at asc) as inquiry_level,
 i.state,
 case when i.check_in_dt::date = i.check_out_dt::date then 'dead' --'dead' state, guest didn't stay, mark as dead inquiry; upstream to fix
      when i.check_in_dt::date <> i.check_out_dt::date then 'active' end as state_derived,
 ' | inquiry_state_derived: '||
 case when i.check_in_dt::date = i.check_out_dt::date then 'dead'
      when i.check_in_dt::date <> i.check_out_dt::date then 'active' end ||
 ' | event_type_derived: '||
 case when p.parent_inquiry_id = i.inquiry_id then 'initial_inquiry'
      when i.unit_id <> lead(i.unit_id) over (partition by p.parent_inquiry_id order by i.created_at asc) then 'relocation' --initial unit <> next unit
      when (i.unit_id <> lead(i.unit_id) over (partition by p.parent_inquiry_id order by i.created_at asc)) and (abs(datediff(day,i.check_in_dt::date,p.parent_inquiry_check_in_dt)) >=1 or abs(datediff(day,i.check_out_dt::date,p.parent_inquiry_check_out_dt)) >= 1) then 'extension_and_relocation'
      when abs(datediff(day,i.check_in_dt::date,p.parent_inquiry_check_in_dt)) >=1 or abs(datediff(day,i.check_out_dt::date,p.parent_inquiry_check_out_dt)) >= 1 then 'extension'
      else 'inquiry_modification' end ||
  ' | stay_event_derived: '||
   case when i.created_at::date < p.check_in_dt::date then 'pre_stay'
        when i.created_at::date >= p.check_in_dt::date and i.created_at::date <= p.check_out_dt::date then 'inter_stay'
        when i.created_at::date > p.check_out_dt::date then 'post_stay' end ||
  ' | source_state: '||i.state||' | source_status: '||i.status as event_detail,
 i.created_at as event_timestamp
FROM str_inquiries i
JOIN parent_inquiry p ON i.inquiry_id = p.inquiry_id
),

--add charges from fact_inquiry_stage
sub_final_cte as
(
SELECT
 coalesce(i.parent_inquiry_id,fi.inquiry_id) as parent_inquiry_id
 ,coalesce(i.parent_inquiry_booked_at,fi.booked_at) as parent_inquiry_booked_at
 ,coalesce(i.parent_inquiry_check_in_dt,fi.check_in_dt) as parent_inquiry_check_in_dt
 ,coalesce(i.parent_inquiry_check_out_dt,fi.check_out_dt) as parent_inquiry_check_out_dt
 ,coalesce(i.inquiry_id,fi.inquiry_id) as inquiry_id
 ,fi.table_source
 ,coalesce(i.currency_code,fi.currency_code) as currency_code
 ,coalesce(i.booked_at,fi.booked_at) as booked_at
 ,coalesce(i.check_in_dt,fi.check_in_dt) as check_in_dt
 ,coalesce(i.check_out_dt,fi.check_out_dt) as check_out_dt
 ,coalesce(i.final_check_in_dt,fi.check_in_dt) as final_check_in_dt
 ,coalesce(i.final_check_out_dt,fi.check_out_dt) as final_check_out_dt
 ,coalesce(i.final_booked_at,fi.booked_at) as final_booked_at
 ,coalesce(i.inquiry_level,1) as inquiry_level
 ,fi.total_local
 ,fi.base_local
 ,fi.taxes_local
 ,fi.cleaning_local
 ,fi.channel_commission_local
 ,fi.discounts_local
 ,fi.hospitality_discount_local
 ,fi.incidentals_local
 ,coalesce(i.state,fi.state) as state
 ,coalesce(i.event_detail,'lease') as event_detail
 ,coalesce(i.event_timestamp,fi.updated_at) as event_timestamp
 ,coalesce(i.state_derived,fi.state_derived) as state_derived
 --case when i.state_derived = 'active' and i.booked_at::date = i.final_booked_at::date then 'Y'
 --     when i.state_derived = 'active' and i.booked_at::date <> i.final_booked_at::date then 'N' else 'N' end as booked_decode, -- if booked_val matches final
 ,case when i.state_derived = 'active' and i.check_in_dt::date = i.final_check_in_dt::date then 'Y'
      when i.state_derived = 'active' and i.check_in_dt::date <> i.final_check_in_dt::date then 'N' else 'N' end as check_in_dt_match -- if inquiry check_in_dt matches final
 ,case when i.state_derived = 'active' and i.check_out_dt::date = i.final_check_out_dt::date then 'Y'
      when i.state_derived = 'active' and i.check_out_dt::date <> i.final_check_out_dt::date then 'N' else 'N' end as check_out_dt_match -- if inquiry check_out_dt matches final
 ,case when (i.state_derived = 'dead' or i.state = 'dead') and count(i.inquiry_id) over (partition by i.parent_inquiry_id) > 1 then 'IGNORE'
      when i.state in ('inquiry', 'on_hold') then 'IGNORE'
      else 'VALID' end as charge_decode --ignore charges based on state and derived state
 ,check_in_dt_match||'-'||check_out_dt_match as stay_concat
 ,case when stay_concat in ('Y-N','N-Y') then 'inter-stay'  --changes happened within stay
      when stay_concat in ('Y-Y') then 'full-stay'         -- entire duration of stay
      when stay_concat in ('N-N') and i.check_in_dt<>i.check_out_dt then 'mid-stay' 
      when stay_concat in ('N-N') and i.check_in_dt=i.check_out_dt then 'invalid-stay' end as stay_decode
FROM inquiry_consol i
RIGHT JOIN {{ref('fact_inquiry_stage')}} fi ON i.inquiry_id = fi.inquiry_id
and fi.table_source = case when i.inquiry_id is not null then 'inquiries' else 'lease_inquiries' end
WHERE fi.city not ilike 'north pole'
),


decode_extract as
(
SELECT
 s.parent_inquiry_id,
 s.parent_inquiry_booked_at,
 s.parent_inquiry_check_in_dt,
 s.parent_inquiry_check_out_dt,
 s.inquiry_id,
 s.table_source,
 s.currency_code,
 s.booked_at,
 s.check_in_dt,
 s.check_out_dt,
 s.final_check_in_dt,
 s.final_check_out_dt,
 s.final_booked_at,
 s.inquiry_level,
 s.total_local,
 s.base_local,
 s.taxes_local,
 s.cleaning_local,
 s.channel_commission_local,
 s.discounts_local,
 s.hospitality_discount_local,
 s.incidentals_local,
 s.state,
 s.event_detail||' | stay_decode: '||s.stay_decode as event_detail,
 s.event_timestamp,
 s.state_derived,
 --s.booked_decode,
 s.charge_decode,
 case when s.stay_decode = 'full-stay' then 100
      when s.stay_decode = 'inter-stay' then 100
      when s.stay_decode = 'mid-stay' then 100
      when s.stay_decode = 'invalid-stay' then 1 else 0 end as stay_priority_decode, --assigning numeric values for prioritizing and comparison later
 s.charge_decode||'-'||stay_priority_decode--||'-'||s.booked_decode 
 as val_decode,
 --case when s.charge_decode = 'VALID' then max(stay_priority_decode) over (partition by s.parent_inquiry_id, charge_decode)
 --     when s.charge_decode = 'IGNORE' then 0 else 0 end as stay_val_decode,
 case when val_decode = 'VALID-100' then 'SUM_OVER'
      when val_decode = 'VALID-10' then 'AS_IS_VAL' 
      when table_source='lease_inquiries' then 'AS_IS_VAL' else 'IGNORE' end as decode
FROM sub_final_cte s
),

--decode the type of aggregation to apply to each row in parent_inquiry_id block
final as
(
SELECT
 s.parent_inquiry_id,
 s.parent_inquiry_booked_at,
 s.parent_inquiry_check_in_dt,
 s.parent_inquiry_check_out_dt,
 s.inquiry_id,
 s.table_source,
 s.currency_code,
 s.booked_at,
 s.check_in_dt,
 s.check_out_dt,
 s.final_check_in_dt,
 s.final_check_out_dt,
 s.final_booked_at,
 s.inquiry_level,
 s.total_local,
 s.base_local,
 s.taxes_local,
 s.cleaning_local,
 s.channel_commission_local,
 s.discounts_local,
 s.hospitality_discount_local,
 s.incidentals_local,
 s.state,
 s.event_detail,
 s.event_timestamp,
 s.state_derived,
 --s.booked_decode,
 s.charge_decode,
 s.stay_priority_decode,
 s.val_decode,
 --s.stay_val_decode,
 case when s.decode = 'IGNORE' then 'IGNORE'
      when s.decode is null then 'AS_IS_VAL'
--        when s.decode = 'AS_IS_VAL' and s.stay_priority_decode < s.stay_val_decode then 'IGNORE'
        else s.decode end as decode -- there will be 3 types of aggregations on charges AS_IS_VAL, SUM_OVER and IGNORE
FROM decode_extract s
),

negative as
(
SELECT
 parent_inquiry_id,
 parent_inquiry_booked_at,
 parent_inquiry_check_in_dt,
 parent_inquiry_check_out_dt,
 inquiry_id,
 table_source,
 currency_code,
 booked_at,
 check_in_dt,
 check_out_dt,
 final_check_in_dt,
 final_check_out_dt,
 final_booked_at,
 inquiry_level,
 total_local,
 base_local,
 taxes_local,
 cleaning_local,
 channel_commission_local,
 discounts_local,
 hospitality_discount_local,
 incidentals_local,
 case when decode = 'IGNORE' then 0
      when decode = 'AS_IS_VAL' then base_local
      when datediff('day',final_check_in_dt,final_check_out_dt) = 0 then 0
      when decode = 'SUM_OVER' then (sum(base_local) over (partition by parent_inquiry_id, table_source)
                                     /case when sum(case when state = 'booked' and check_in_dt<>check_out_dt then datediff('day',check_in_dt, check_out_dt) else 0 end) 
                                                    over (partition by parent_inquiry_id, table_source) = 0 then datediff('day',final_check_in_dt,final_check_out_dt)
                                           else sum(case when state = 'booked' and check_in_dt<>check_out_dt then datediff('day',check_in_dt, check_out_dt) else 0 end) 
                                                    over (partition by parent_inquiry_id, table_source) end)
                                     *datediff('day',check_in_dt,check_out_dt) end as base_local_adj,
 case when decode = 'IGNORE' then 0
      when decode = 'AS_IS_VAL' then taxes_local
      when datediff('day',final_check_in_dt,final_check_out_dt) = 0 then 0
      when decode = 'SUM_OVER' then (sum(taxes_local) over (partition by parent_inquiry_id, table_source)
                                     /case when sum(case when state = 'booked' and check_in_dt<>check_out_dt then datediff('day',check_in_dt, check_out_dt) else 0 end) 
                                                    over (partition by parent_inquiry_id, table_source) = 0 then datediff('day',final_check_in_dt,final_check_out_dt)
                                           else sum(case when state = 'booked' and check_in_dt<>check_out_dt then datediff('day',check_in_dt, check_out_dt) else 0 end) 
                                                    over (partition by parent_inquiry_id, table_source) end)
                                     *datediff('day',check_in_dt,check_out_dt) end as taxes_local_adj,
 case when decode = 'IGNORE' then 0
      when decode = 'AS_IS_VAL' then cleaning_local
      when datediff('day',final_check_in_dt,final_check_out_dt) = 0 then 0
      when decode = 'SUM_OVER' then (sum(cleaning_local) over (partition by parent_inquiry_id, table_source)
                                     /case when sum(case when state = 'booked' and check_in_dt<>check_out_dt then datediff('day',check_in_dt, check_out_dt) else 0 end) 
                                                    over (partition by parent_inquiry_id, table_source) = 0 then datediff('day',final_check_in_dt,final_check_out_dt)
                                           else sum(case when state = 'booked' and check_in_dt<>check_out_dt then datediff('day',check_in_dt, check_out_dt) else 0 end) 
                                                    over (partition by parent_inquiry_id, table_source) end)
                                     *datediff('day',check_in_dt,check_out_dt) end as cleaning_local_adj,
 case when decode = 'IGNORE' then 0
      when decode = 'AS_IS_VAL' then channel_commission_local
      when datediff('day',final_check_in_dt,final_check_out_dt) = 0 then 0
      when decode = 'SUM_OVER' then (sum(channel_commission_local) over (partition by parent_inquiry_id, table_source)
                                     /case when sum(case when state = 'booked' and check_in_dt<>check_out_dt then datediff('day',check_in_dt, check_out_dt) else 0 end)
                                                    over (partition by parent_inquiry_id, table_source) = 0 then datediff('day',final_check_in_dt,final_check_out_dt)
                                           else sum(case when state = 'booked' and check_in_dt<>check_out_dt then datediff('day',check_in_dt, check_out_dt) else 0 end)
                                                    over (partition by parent_inquiry_id, table_source) end)
                                     *datediff('day',check_in_dt,check_out_dt) end as channel_commission_local_adj,
 case when decode = 'IGNORE' then 0
      when decode = 'AS_IS_VAL' then discounts_local
      when datediff('day',final_check_in_dt,final_check_out_dt) = 0 then 0
      when decode = 'SUM_OVER' then (sum(discounts_local) over (partition by parent_inquiry_id, table_source)
                                     /case when sum(case when state = 'booked' and check_in_dt<>check_out_dt then datediff('day',check_in_dt, check_out_dt) else 0 end)
                                                    over (partition by parent_inquiry_id, table_source) = 0 then datediff('day',final_check_in_dt,final_check_out_dt)
                                           else sum(case when state = 'booked' and check_in_dt<>check_out_dt then datediff('day',check_in_dt, check_out_dt) else 0 end)
                                                    over (partition by parent_inquiry_id, table_source) end)
                                     *datediff('day',check_in_dt,check_out_dt) end as discounts_local_adj,
 case when decode = 'IGNORE' then 0
      when decode = 'AS_IS_VAL' then hospitality_discount_local
      when datediff('day',final_check_in_dt,final_check_out_dt) = 0 then 0
      when decode = 'SUM_OVER' then (sum(hospitality_discount_local) over (partition by parent_inquiry_id, table_source)
                                     /case when sum(case when state = 'booked' and check_in_dt<>check_out_dt then datediff('day',check_in_dt, check_out_dt) else 0 end)
                                                    over (partition by parent_inquiry_id, table_source) = 0 then datediff('day',final_check_in_dt,final_check_out_dt)
                                           else sum(case when state = 'booked' and check_in_dt<>check_out_dt then datediff('day',check_in_dt, check_out_dt) else 0 end)
                                                    over (partition by parent_inquiry_id, table_source) end)
                                     *datediff('day',check_in_dt,check_out_dt) end as hospitality_discount_local_adj,
 case when decode = 'IGNORE' then 0
      when decode = 'AS_IS_VAL' then incidentals_local
      when datediff('day',final_check_in_dt,final_check_out_dt) = 0 then 0
      when decode = 'SUM_OVER' then (sum(incidentals_local) over (partition by parent_inquiry_id, table_source)
                                     /case when sum(case when state = 'booked' and check_in_dt<>check_out_dt then datediff('day',check_in_dt, check_out_dt) else 0 end)
                                                    over (partition by parent_inquiry_id, table_source) = 0 then datediff('day',final_check_in_dt,final_check_out_dt)
                                           else sum(case when state = 'booked' and check_in_dt<>check_out_dt then datediff('day',check_in_dt, check_out_dt) else 0 end)
                                                    over (partition by parent_inquiry_id, table_source) end)
                                     *datediff('day',check_in_dt,check_out_dt) end as incidentals_local_adj,
 state,
 ' | booked_at_match: '||--booked_decode||
 ' | charge_include: '||charge_decode||
 event_detail ||
  ' |decode_val_ref: charge_aggr - stay_priority - stay_val  : '||decode||' - '||stay_priority_decode--||' - '||stay_val_decode 
  as event_detail,
 event_timestamp
FROM final f
)

SELECT
 parent_inquiry_id,
 parent_inquiry_booked_at,
 parent_inquiry_check_in_dt,
 parent_inquiry_check_out_dt,
 inquiry_id,
 table_source,
 currency_code,
 booked_at,
 check_in_dt,
 check_out_dt,
 final_check_in_dt,
 final_check_out_dt,
 final_booked_at,
 inquiry_level,
 total_local,
 taxes_local,
 cleaning_local,
 channel_commission_local,
 discounts_local,
 incidentals_local,
 taxes_local_adj,
 cleaning_local_adj,
 channel_commission_local_adj,
 discounts_local_adj,
 incidentals_local_adj,
 state,
 case when base_local_adj + incidentals_local_adj + cleaning_local_adj < 0 then 'base_negative'
  else event_detail end as event_detail,
 event_timestamp,
 hospitality_discount_local,
 hospitality_discount_local_adj,
 case when base_local_adj + incidentals_local_adj + cleaning_local_adj < 0 then 0 else base_local_adj end as base_local_adj,
 base_local
FROM negative
