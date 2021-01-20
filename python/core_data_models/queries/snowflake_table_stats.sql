SELECT
    table_catalog||'.'||table_schema||'.'||table_name as table_name,
    row_count as record_count,
    last_altered::timestamp_ntz as updated_at,
    'owner_role: '||table_owner||' now: '||current_timestamp::timestamp_ntz as notes
FROM {{prod_repl_db}}.INFORMATION_SCHEMA.TABLES
WHERE 1=1
    and table_catalog = '{{prod_repl_db}}'
    and table_schema = '{{cdm_table_nm}}'
    and row_count is not null
