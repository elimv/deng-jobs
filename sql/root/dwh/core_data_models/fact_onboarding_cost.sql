{{
    config(
        materialized="table",
        schema = "staging"
    )
}}


WITH raw_lac AS (
  SELECT
    DISTINCT  CONCAT(TRANSACTION_NUMBER,'-',TRANSACTION_LINE_ID) as id,
    t.TRANSACTION_ID ,tl.TRANSACTION_LINE_ID,

    CASE
      WHEN e.sonder_unit_id IS NOT NULL THEN e.full_name
      WHEN l.name = 'New York' THEN 'New York City'
      WHEN l.name = 'Washington' THEN 'Washington D.C.'
      ELSE split_part(l.name, ' (', 1)
    END AS TRANSACTION_REF,
    --- CITY_RAW is required for accuracy check but can be dropped
    l.name AS CITY_RAW, 
    CASE 
      WHEN c.id is not null then c.name 
      WHEN l.name ilike '%(old)%' THEN replace(l.name, '(old) ', '')
      WHEN l.name = 'New York' THEN 'New York City'
      WHEN l.name = 'Washington' THEN 'Washington D.C.'
      WHEN l.name ilike '%Hospitalité%' THEN replace(replace(l.name, 'Hospitalité ', ''), 'é', 'e')
      WHEN ( l.name ilike '%Warehouse - ROM%' OR l.name ilike 'Italy' ) THEN 'Rome'
      WHEN l.name ilike '%Warehouse - MIA%' THEN 'Miami'
      WHEN l.name ilike '%Warehouse - DEN%' THEN 'Denver'
      WHEN ( l.name ilike '%MXC%' OR l.name ilike '%Mexico%' ) THEN 'Mexico City'
      ELSE split_part(l.name, ' (', 1) END AS CITY,
    CASE WHEN bu.id is not null then rtrim(REGEXP_SUBSTR(u.internal_ref, '^\\D{3,5}[[:space:]]{1}\\-[[:space:]]{1,2}(\\D{1,2}[[:space:]]{1}\\-[[:space:]]{1}){0,1}[A-Z0-9]+([[:space:]])?'), ' - ')::text
         WHEN b.internal_ref is not null then rtrim(REGEXP_SUBSTR(b.internal_ref, '^\\D{3,5}[[:space:]]{1}\\-[[:space:]]{1,2}(\\D{1,2}[[:space:]]{1}\\-[[:space:]]{1}){0,1}[A-Z0-9]+([[:space:]])?'), ' - ')::text 
    ELSE 'Unassigned' END AS Building,
    CASE WHEN u.id is not null then u.internal_ref
    ELSE 'Unassigned' END AS Unit, 
    coalesce( replace(eu.full_name, split_part(eu.full_name, ' ', 1), ''), 'Unassigned') AS vendor,
    tl.memo AS description,
    CASE WHEN cl.name ilike '%outboarding%' THEN 'Outboarding'
        WHEN cl.name ilike '%Refreshes%' THEN 'Refreshes'
        WHEN cl.name is null then 'No Class'
        ELSE 'Onboarding'
    END AS CLASS_TYPE,
    cl.name as CLASSNAME,
    t.trandate :: date AS transaction_date,
    coa.CATEGORY_PNL,
    CASE WHEN ol.id is not null then ol.CATEGORY_ONBOARDING
        ELSE ol1.CATEGORY_ONBOARDING
    END AS CATEGORY_ONBOARDING,
    CASE WHEN ol.id is not null  then ol.cost_type
        ELSE ol1.cost_type
    END AS cost_type,
    coa.CATEGORY_COA,
    a.name AS account,
    a.accountnumber AS accountnumber,
    to_date(ap.starting) AS Account_Period_Date,
    ap.name AS Accounting_Month_Name,
    tl.amount AS unit_cost_local,
    tl.amount AS line_cost_local,
    round((tl.amount * AVERAGE_RATE), 2) as line_cost 
  FROM
    netsuite_public.transactions t
    JOIN netsuite_public.transaction_lines tl ON t.transaction_id = tl.TRANSACTION_ID
    LEFT JOIN   netsuite_public.entity e on COALESCE(tl.UNIT_LINE_ID,t.UNIT_BODY_ID) = e.ENTITY_ID
    LEFT JOIN  {{source('flatbook', 'units')}}  u  ON e.sonder_unit_id = to_varchar(u.id)
    LEFT JOIN  {{source('flatbook', 'buildings')}} bu on bu.id = u.building_id
    LEFT JOIN  {{source('flatbook', 'buildings')}} b on b.internal_ref = e.BUILDING_CODE
    LEFT JOIN  {{source('flatbook', 'cities')}} c on c.id = COALESCE(u.city_id,b.city_id)
    LEFT JOIN NETSUITE_PUBLIC.ACCOUNTING_PERIODS AP ON T.ACCOUNTING_PERIOD_ID = AP.ACCOUNTING_PERIOD_ID
    LEFT JOIN netsuite_public.accounts a ON tl.account_id = a.account_id
    LEFT JOIN netsuite_public.entity eu ON eu.entity_id = t.entity_id
    LEFT JOIN netsuite_public.locations l ON tl.location_id = l.location_id
    LEFT JOIN netsuite_public.classes cl ON tl.class_id = cl.class_id
    JOIN netsuite_public.CONSOLIDATED_EXCHANGE_RATES cer ON tl.SUBSIDIARY_ID = cer.FROM_SUBSIDIARY_ID
    AND cer.ACCOUNTING_PERIOD_ID = T.ACCOUNTING_PERIOD_ID and To_SUBSIDIARY_ID = 1
    JOIN netsuite_public.SUBSIDIARIES subFrom ON cer.FROM_SUBSIDIARY_ID = subFrom.SUBSIDIARY_ID
    JOIN {{source('dashboards','CHART_OF_ACCOUNT_LOOKUP')}} coa ON coa.accountnumber = a.accountnumber
    LEFT JOIN {{source('dashboards','ONBOARDING_LOOKUP')}} ol ON ol.CATEGORY_PNL = coa.CATEGORY_PNL
    AND ol.override_account = a.accountnumber
    LEFT JOIN {{source('dashboards','ONBOARDING_LOOKUP')}} ol1 ON ol1.CATEGORY_PNL = coa.CATEGORY_PNL
    AND ol1.OVERRIDE_ACCOUNT IS NULL
  WHERE ( a.accountnumber ilike '73%' OR cl.name ilike 'Onboarding' )
    AND FROM_SUBSIDIARY_ID <> To_SUBSIDIARY_ID AND t.status not in ('Pending Approval','Rejected','Cancelled')
),


fact_onboarding_cost AS (
  SELECT
    DISTINCT lac.*,
  u.total_units,
    CASE
      WHEN lac.UNIT not like 'Unassigned' THEN 'Unit'
      WHEN (regexp_count(lac.TRANSACTION_REF, '-') > 1)
      AND split_part( lac.TRANSACTION_REF, '-', regexp_count(lac.TRANSACTION_REF, '-') + 1) ilike '%bldg%' THEN 'Building'
      WHEN (regexp_count(lac.TRANSACTION_REF, '-') > 1)
      AND split_part( lac.TRANSACTION_REF,'-',regexp_count(lac.TRANSACTION_REF, '-') + 1) ilike '%lobb%' THEN 'Lobby'
      WHEN (regexp_count(lac.TRANSACTION_REF, '-') > 1)
      AND split_part( lac.TRANSACTION_REF,'-',regexp_count(lac.TRANSACTION_REF, '-') + 1) ilike '%SNDRWH%' THEN 'Warehouse'
      WHEN (regexp_count(lac.TRANSACTION_REF, '-') > 1)
      AND split_part( lac.TRANSACTION_REF, '-', regexp_count(lac.TRANSACTION_REF, '-') + 1) ilike '%SNDROF%' THEN 'Office'
      WHEN (regexp_count(lac.TRANSACTION_REF, '-') > 1)
      AND split_part(lac.TRANSACTION_REF,'-',regexp_count(lac.TRANSACTION_REF, '-') + 1) ilike '%COMM%' THEN 'Common'
      WHEN (regexp_count(lac.TRANSACTION_REF, '-') > 1)
      AND (regexp_like((split_part(lac.TRANSACTION_REF,'-',regexp_count(lac.TRANSACTION_REF, '-') + 1)),'.*[0-9].*')
      OR (split_part(lac.TRANSACTION_REF,'-',regexp_count(lac.TRANSACTION_REF, '-') + 1)) ilike '%oth%') THEN 'Other'
      WHEN (regexp_count(lac.TRANSACTION_REF, '-') > 1) THEN INITCAP(split_part(lac.TRANSACTION_REF,'-',regexp_count(lac.TRANSACTION_REF, '-') + 1))
      ELSE 'Unassigned'
    END AS SPACE
  FROM
    RAW_LAC lac
    left join (select BUILDING_REF,count(distinct INTERNAL_REF) as total_units from {{ref('dim_unit')}} group by BUILDING_REF) as u on u.BUILDING_REF = lac.BUILDING
  WHERE
    accountnumber IS NOT NULL
)

SELECT
  DISTINCT ID,
  TRANSACTION_ID,
  TRANSACTION_LINE_ID,
  TRANSACTION_REF,
  CITY,
  CITY_RAW,
  BUILDING,
  SPACE,
  UNIT,
  TOTAL_UNITS,
  CATEGORY_COA,
  CATEGORY_PNL,
  CATEGORY_ONBOARDING,
  COST_TYPE,
  CLASS_TYPE,
  CLASSNAME,
  ACCOUNTNUMBER,
  ACCOUNT,
  DESCRIPTION,
  VENDOR,
  Account_Period_Date,
  TRANSACTION_DATE,
  UNIT_COST_local,
  LINE_COST_local,
  LINE_COST
FROM
  fact_onboarding_cost