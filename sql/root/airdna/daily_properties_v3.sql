{{ config(
    materialized = 'incremental',
    unique_key = ['property_id', 'file_name'],
    incremental_strategy = 'merge'
) }}


with deduped_airdna_v3_staging as (
 select *
    from (
        select *,
               row_number() over (
                   partition by property_id, file_name
                   order by file_name
               ) as row_num
        from {{ source('airdna_v3_staging', 'daily_properties_v3_staging') }}
    )
    where row_num = 1
)

select * from deduped_airdna_v3_staging