

{% snapshot snapshot_unit %}

    {{
        config(
          target_database='dwh',
          target_schema='snapshots',
          unique_key='id',
          
          strategy='timestamp',
          updated_at='updated_at',
        )
    }}
    
    -- Pro-Tip: Use sources in snapshots!
    select * from {{ source('flatbook', 'units') }}
    
{% endsnapshot %}