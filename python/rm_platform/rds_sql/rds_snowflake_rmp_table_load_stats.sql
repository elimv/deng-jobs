SELECT
    source_dataset,
    target_table,
    row_count,
    loaded_at,
    load_date
FROM rm_platform.table_load_stat
WHERE load_date = (SELECT
                    max(load_date) as load_date
                   FROM rm_platform.table_load_stat)