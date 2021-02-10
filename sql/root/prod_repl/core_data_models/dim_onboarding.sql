{{
    config(
        materialized="table",
        schema = "staging"
    )
}}

with  project_group as(
Select distinct 
ds.id,ds.internal_ref,dg2.name,ds.type,dpi.project_id, db.INTERNAL_REF as BUILDING_REF,
concat(db.internal_ref,' ',(case when dg2.name = 'Unassigned' then 'P' when dg2.type = 'Project' then Concat(left(dg2.name,1), right(dg2.name, length(dg2.name)-8)) else null end)) as project_name
from {{source('panorama_public', 'spaces')}} ds
left join {{source('flatbook', 'buildings')}}  db on db.id = ds.flatbook_building_id
left join {{source('panorama_public', 'pipeline_instances')}} dpi on dpi.space_id = ds.id
left join {{source('panorama_public', 'GROUPINGS')}} dg2 on dg2.id = dpi.project_id and dg2.type = 'Project'
 ) 
 
, project_size as(
 
Select 
pg1.*,pg.project_size
,Case When pg.project_size < 10 THEN '1-9'
When pg.project_size < 25 THEN '10-24'
When pg.project_size < 50 THEN '25-49'
When pg.project_size < 75 THEN '50-74'
When pg.project_size < 100 THEN '75-99'
When pg.project_size < 125 THEN '100-124'
When pg.project_size < 150 THEN '125-149'
When pg.project_size < 175 THEN '150-174'
When pg.project_size < 200 THEN '175-199'
When pg.project_size < 225 THEN '200-224'
When pg.project_size < 250 THEN '225-249'  
When pg.project_size < 275 THEN '250-274'
When pg.project_size < 300 THEN '275-300'
ELSE '300+' END AS project_size_group
from project_group as pg1
left join (select distinct project_name ,count(project_name) as project_size from project_group where type ilike 'unit' group by 1 ) pg on pg1.project_name = pg.project_name

)


  Select  distinct s.id as Onboarding_id,s.INTERNAL_REF as ONBOARDING_REF, s.flatbook_id ,s.FLATBOOK_TABLE,s.type, ps.BUILDING_REF,
  Coalesce(u.building_id, cuf.building_id) as building_id,building_size,BUILDING_COMMON_SPACES ,Coalesce(u.city,c.name) as City, REGION
  , ps.project_id,ps.PROJECT_NAME,ps.PROJECT_size, ps.project_size_group,u.DEAL_ID,dv.PROPERTY_TYPE  
  --, dv.status as deal_status, dv.stage as DEAL_STAGE 
  , u.availability_start_date, u.bookable_at,u.final_guest_ready_date
,u.sign_date as sign_date
,Coalesce(u.life_status, s.life_status) as life_status
   from {{source('panorama_public', 'spaces')}} s
  left join {{ref('dim_unit')}} u on u.id = s.flatbook_id and s.type='Unit'
left join {{source('flatbook', 'cuf_spaces')}} cuf on cuf.id = s.flatbook_id and s.type='SharedSpace'
LEFT JOIN {{source('flatbook', 'buildings')}} b on b.id = s.flatbook_building_id
LEFT JOIN {{source('flatbook', 'cities')}} c on b.city_id = c.id
left join {{source('dashboards', 'city_regions')}} cr on cr.city = Coalesce(u.city,c.name)
 left join  (select building_id,count(distinct INTERNAL_REF) as building_size from {{ref('dim_unit')}}  where life_status!='dead' group by building_id) as bsize on bsize.building_id = Coalesce(u.building_id, cuf.building_id)
left join  (select building_id,count(distinct INTERNAL_REF) as BUILDING_COMMON_SPACES from {{source('flatbook', 'cuf_spaces')}}  where status !='D' group by building_id) as cspace on cspace.building_id = Coalesce(u.building_id, cuf.building_id)
   left join  project_size ps on ps.id = s.id
   left join  {{source('dragonfly_pipedrive', 'deals_view')}} dv on dv.id = u.DEAL_ID
where b.town not ilike 'North Pole'








