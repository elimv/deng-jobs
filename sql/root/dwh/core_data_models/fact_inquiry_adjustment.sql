{{
    config(
        materialized='table'
    )
}}

--TO-DO: cte inquiry_nest has 35 nesting levels as workaround for Snowflake recursive iteration feature
--inquiries have max 3 levels of nesting as of 2020-04-23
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
                                                                      FROM prod_repl.flatbook.inquiries p  
                                                                      LEFT JOIN prod_repl.flatbook.inquiries c on c.id = p.referring_inquiry_id
                                                                      --WHERE p.id in (933167, 933945, 933948, 933951, 932446)
                                                                    ) p1
                                                                    LEFT JOIN prod_repl.flatbook.inquiries c1 on c1.id = p1.referring_inquiry_id
                                                                  ) p2
                                                                  LEFT JOIN prod_repl.flatbook.inquiries c2 on c2.id = p2.referring_inquiry_id
                                                                ) p3
                                                                LEFT JOIN prod_repl.flatbook.inquiries c3 on c3.id = p3.referring_inquiry_id
                                                              ) p4  
                                                              LEFT JOIN prod_repl.flatbook.inquiries c4 on c4.id = p4.referring_inquiry_id
                                                            ) p5
                                                            LEFT JOIN prod_repl.flatbook.inquiries c5 on c5.id = p5.referring_inquiry_id
                                                          ) p6
                                                          LEFT JOIN prod_repl.flatbook.inquiries c6 on c6.id = p6.referring_inquiry_id
                                                        ) p7
                                                        LEFT JOIN prod_repl.flatbook.inquiries c7 on c7.id = p7.referring_inquiry_id
                                                      ) p8
                                                      LEFT JOIN prod_repl.flatbook.inquiries c8 on c8.id = p8.referring_inquiry_id
                                                    ) p9
                                                    LEFT JOIN prod_repl.flatbook.inquiries c9 on c9.id = p9.referring_inquiry_id
                                                  ) p10
                                                  LEFT JOIN prod_repl.flatbook.inquiries c10 on c10.id = p10.referring_inquiry_id
                                                ) p11
                                                LEFT JOIN prod_repl.flatbook.inquiries c11 on c11.id = p11.referring_inquiry_id
                                              ) p12
                                              LEFT JOIN prod_repl.flatbook.inquiries c12 on c12.id = p12.referring_inquiry_id
                                            ) p13
                                            LEFT JOIN prod_repl.flatbook.inquiries c13 on c13.id = p13.referring_inquiry_id  
                                          ) p14
                                          LEFT JOIN prod_repl.flatbook.inquiries c14 on c14.id = p14.referring_inquiry_id  
                                        ) p15
                                        LEFT JOIN prod_repl.flatbook.inquiries c15 on c15.id = p15.referring_inquiry_id  
                                      ) p16
                                      LEFT JOIN prod_repl.flatbook.inquiries c16 on c16.id = p16.referring_inquiry_id    
                                    ) p17
                                    LEFT JOIN prod_repl.flatbook.inquiries c17 on c17.id = p17.referring_inquiry_id    
                                  ) p18
                                  LEFT JOIN prod_repl.flatbook.inquiries c18 on c18.id = p18.referring_inquiry_id  
                                ) p19
                                LEFT JOIN prod_repl.flatbook.inquiries c19 on c19.id = p19.referring_inquiry_id      
                              ) p20
                              LEFT JOIN prod_repl.flatbook.inquiries c20 on c20.id = p20.referring_inquiry_id      
                            ) p21
                            LEFT JOIN prod_repl.flatbook.inquiries c21 on c21.id = p21.referring_inquiry_id      
                          ) p22
                          LEFT JOIN prod_repl.flatbook.inquiries c22 on c22.id = p22.referring_inquiry_id      
                        ) p23
                        LEFT JOIN prod_repl.flatbook.inquiries c23 on c23.id = p23.referring_inquiry_id      
                      ) p24
                      LEFT JOIN prod_repl.flatbook.inquiries c24 on c24.id = p24.referring_inquiry_id      
                    ) p25
                    LEFT JOIN prod_repl.flatbook.inquiries c25 on c25.id = p25.referring_inquiry_id      
                  ) p26
                  LEFT JOIN prod_repl.flatbook.inquiries c26 on c26.id = p26.referring_inquiry_id      
                ) p27
                LEFT JOIN prod_repl.flatbook.inquiries c27 on c27.id = p27.referring_inquiry_id      
              ) p28
              LEFT JOIN prod_repl.flatbook.inquiries c28 on c28.id = p28.referring_inquiry_id      
            ) p29
            LEFT JOIN prod_repl.flatbook.inquiries c29 on c29.id = p29.referring_inquiry_id      
          ) p30
          LEFT JOIN prod_repl.flatbook.inquiries c30 on c30.id = p30.referring_inquiry_id      
        ) p31
        LEFT JOIN prod_repl.flatbook.inquiries c31 on c31.id = p31.referring_inquiry_id      
      ) p32
      LEFT JOIN prod_repl.flatbook.inquiries c32 on c32.id = p32.referring_inquiry_id      
    ) p33
    LEFT JOIN prod_repl.flatbook.inquiries c33 on c33.id = p33.referring_inquiry_id      
  ) p34
  LEFT JOIN prod_repl.flatbook.inquiries c34 on c34.id = p34.referring_inquiry_id      
) p35
LEFT JOIN prod_repl.flatbook.inquiries c35 on c35.id = p35.referring_inquiry_id   
),


str_inquiries as
(
SELECT 
  id as inquiry_id,
  status,
  unit_id,
  check_in_dt as checkin,
  check_out_dt as checkout,
  state,
  booked_at,
  min(created_at) as created_at,
  max(updated_at) as updated_at
FROM prod_repl.flatbook.inquiries
WHERE 1=1
-- and referring_inquiry_id in (17921, 13095)
--and  id in (932446, 933167, 933945, 933948, 933951)
GROUP BY 1,2,3,4,5,6,7  
),

parent_inquiry_attr as
(
SELECT distinct
 p.parent_inquiry_id,
 coalesce(i.booked_at, i.created_at) as parent_inquiry_booked_at,
 i.checkin as parent_inquiry_checkin,
 i.checkout as parent_inquiry_checkout
FROM inquiry_nest p
JOIN str_inquiries i on p.parent_inquiry_id = i.inquiry_id
),

relo_inquiry_attr as
(
SELECT
  c.parent_inquiry_id,
  c.inquiry_id,
  s.checkin,
  s.checkout,
  s.booked_at,
  s.created_at,
  s.updated_at,
  s.state,
  s.status,
  s.unit_id
FROM  
( SELECT 
    parent_inquiry_id,
    max(inquiry_id) as inquiry_id
  FROM inquiry_nest
 --parent_inquiry_id = 17921, 13095 inquiry_id = 17981, 13097
  GROUP BY 1 ) c
LEFT JOIN str_inquiries s on c.inquiry_id = s.inquiry_id  
),

parent_inquiry as
(
SELECT
 i.parent_inquiry_id,
 coalesce(p.parent_inquiry_booked_at, i.created_at) as parent_inquiry_booked_at,
 coalesce(p.parent_inquiry_checkin, r.checkin) as parent_inquiry_checkin,
 coalesce(p.parent_inquiry_checkout, r.checkout) as parent_inquiry_checkout,
 i.inquiry_id,
 r.checkin,
 r.checkout,
 coalesce(r.booked_at, r.created_at) as booked_at,
 r.created_at,
 r.updated_at,
 r.state,
 r.status,
 r.unit_id
FROM inquiry_nest i
LEFT JOIN parent_inquiry_attr p on i.parent_inquiry_id = p.parent_inquiry_id
LEFT JOIN relo_inquiry_attr r on i.parent_inquiry_id = r.parent_inquiry_id
),

inquiry_consol as
(
SELECT
 p.parent_inquiry_id,
 p.parent_inquiry_booked_at,
 p.parent_inquiry_checkin,
 p.parent_inquiry_checkout,
 i.inquiry_id,
 coalesce(i.booked_at, i.created_at) as booked_at,
 i.checkin,
 i.checkout,
 p.checkin as final_checkin,
 p.checkout as final_checkout,
 p.booked_at as final_booked_at,
 row_number() over (partition by p.parent_inquiry_id order by i.created_at asc) as inquiry_level,
 i.state,
 ' | event_type: '||
 case when p.parent_inquiry_id = i.inquiry_id then 'initial_inquiry'
      when i.unit_id <> lead(i.unit_id) over (partition by p.parent_inquiry_id order by i.created_at asc) then 'relocation' --initial unit <> next unit
      when (i.unit_id <> lead(i.unit_id) over (partition by p.parent_inquiry_id order by i.created_at asc)) and (abs(datediff(day,i.checkin::date,p.parent_inquiry_checkin)) >=1 or abs(datediff(day,i.checkout::date,p.parent_inquiry_checkout)) >= 1) then 'extension_and_relocation'
      when abs(datediff(day,i.checkin::date,p.parent_inquiry_checkin)) >=1 or abs(datediff(day,i.checkout::date,p.parent_inquiry_checkout)) >= 1 then 'extension'
      else 'inquiry_modification' end ||
  ' | stay_status: '||
   case when i.created_at::date < p.checkin::date then 'pre-stay'
        when i.created_at::date >= p.checkin::date and i.created_at::date <= p.checkout::date then 'inter-stay'
        when i.created_at::date > p.checkout::date then 'post-stay' end ||
  ' | source_state: '||i.state||' | source_status: '||i.status as event_detail,
 i.created_at as event_timestamp
FROM str_inquiries i
JOIN parent_inquiry p on i.inquiry_id = p.inquiry_id
)

SELECT
 i.parent_inquiry_id,
 i.parent_inquiry_booked_at,
 i.parent_inquiry_checkin,
 i.parent_inquiry_checkout,
 i.inquiry_id,
 i.booked_at,
 i.checkin,
 i.checkout,
 i.final_checkin,
 i.final_checkout,
 i.final_booked_at,
 i.inquiry_level,
 fi.total_local as charge_local,
 fi.total_usd as charge_usd,
 case when i.state = 'booked' and i.inquiry_level = max(i.inquiry_level) over (partition by i.parent_inquiry_id) then sum(fi.total_local) over (partition by i.parent_inquiry_id) else 0 end as charge_local_adj,
 case when i.state = 'booked' and i.inquiry_level = max(i.inquiry_level) over (partition by i.parent_inquiry_id) then sum(fi.total_usd) over (partition by i.parent_inquiry_id) else 0 end as charge_usd_adj,
 i.state,
 i.event_detail,
 i.event_timestamp
FROM inquiry_consol i
LEFT JOIN prod_repl.core_data_models.fact_inquiry fi on i.inquiry_id = fi.inquiry_id and fi.table_source = 'inquiries'