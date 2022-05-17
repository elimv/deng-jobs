WITH
	building_refs_1 AS (
		select DISTINCT internal_ref
		, rtrim(REGEXP_SUBSTR(internal_ref, '^\\D{3,5}[[:space:]]{1}\\-[[:space:]]{1,2}(\\D{1,2}[[:space:]]{1}\\-[[:space:]]{1}){0,1}[A-Z0-9]+([[:space:]])?'), ' - ')::text as building_ref_adj
		FROM {{ source('flatbook', 'units') }}
	)
SELECT
  u.id as id
, u.airbnb_id as airbnb_id
, u.internal_ref as internal_ref
, u.br_count as br_count
, cities.name as city
, n.name as neighborhood
, u.address as address
, concat(u.street_number, ' ') || u.street as address_adj
, sources.name as "SOURCE"
, u.currency as currency
, life_status as life_status
, c.min_sign_date as sign_date
, COALESCE(u.availability_start_dt, phase_lifecycles.LCD_REVISED_DATE)  as availability_start_dt
, u.final_guest_ready_dt as final_guest_ready_dt
, u.bookable_at::date as bookable_at
, COALESCE(CASE WHEN life_status = 'dead' THEN a.max_created_at ELSE NULL END,'3000-01-01') as approx_dead_date
, building_ref_adj as building_ref_adj
FROM {{ source('flatbook', 'units') }} u
	LEFT JOIN (select unit_id, min(sign_date) as min_sign_date from {{ source('flatbook', 'contracts') }} group by 1) c on c.unit_id = u.id
	LEFT JOIN {{ source('flatbook', 'cities') }} on cities.id = u.city_id
	LEFT JOIN {{ source('flatbook', 'sources') }} on sources.id = u.source_id
	LEFT JOIN {{ source('flatbook', 'neighborhoods') }} n on n.id = u.neighborhood_id
	LEFT JOIN building_refs_1 br on br.internal_ref = u.internal_ref
	LEFT JOIN (select auditable_id, max(created_at::date) as max_created_at from {{ source('flatbook', 'audits') }} where auditable_type = 'Unit' and audited_changes like '%%dead%%' group by 1) a on a.auditable_id = u.id
	LEFT JOIN {{ source('flatbook', 'unit_group_attributes') }} as unit_group_attributes
		ON u.id = unit_group_attributes.unit_id
	LEFT JOIN {{ source('flatbook', 'phase_lifecycles') }} as phase_lifecycles
		ON phase_lifecycles.id = unit_group_attributes.phase_lifecycle_id
WHERE 
	source_id in (2,4)
	OR source_id is NULL
ORDER BY 1
