SELECT *
FROM {{ ref('deal_to_opportunity').database }}.information_schema.columns
WHERE table_catalog = '{{ ref("deal_to_opportunity").database | upper }}'
    AND table_schema = '{{ ref("deal_to_opportunity").schema | upper }}'
    AND table_name = '{{ ref("deal_to_opportunity").identifier | upper }}'
    AND column_name = 'PROPERTY_MANAGER_ORG_ID'
    AND data_type != 'NUMBER'
