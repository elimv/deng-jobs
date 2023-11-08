{{
    config(
        materialized='view'
    )
}}

SELECT
    ingestion_timestamp
    , ship_date
    , saddlecreek_internal_id
    , shipment_number
    , shipment_destination
    , backbone_item_sku
    , description
    , purchase_order_number
    , quantity_shipped
FROM {{ source('saddlecreek', 'saddlecreek_outbound_shipment_report')}}
WHERE TRY_TO_DATE(ship_date) IS NOT NULL 