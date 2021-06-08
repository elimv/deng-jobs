{{
    config(
        materialized="view"
    )
}}

    WITH required_items AS (
      SELECT
        fi.fulfillment_id
        , fi.item_id
        , COUNT(*) AS quantity
      FROM {{source('backbone_public', 'fulfillment_items')}} AS fi
      WHERE _fivetran_deleted = FALSE
      GROUP BY fi.fulfillment_id, fi.item_id
    )

    SELECT
      ri1.item_id
      , f.upstream_fulfillment_id
      , s1.id AS upstream_shipment_id
      , COALESCE(s1.state, 'placed') AS upstream_shipment_state
      , f.order_number
      , f.order_type
      , f.order_id
      , f.origin_id
      , CASE
        WHEN f.midpoint_id = f.destination_id THEN NULL
        ELSE f.midpoint_id
      END AS midpoint_id
      , f.destination_id
      , f.order_date
      , f.downstream_fulfillment_id
      , s2.earliest_arrival_at AS arrival_date
      , s2.arrived_at AS arrived_at
      , s2.id AS downstream_shipment_id
      , s2.state AS downstream_shipment_state
      , ri2.quantity AS required_quantity
      , r.received_quantity
      , r.location_id
      , r.latest_item_logged
    FROM required_items AS ri1
    JOIN (
      -- upstream fulfillments for all orders
      SELECT
        COALESCE(
          pof.upstream_fulfillment_id, tof.upstream_fulfillment_id
        ) AS upstream_fulfillment_id
        , COALESCE(pof.upstream_shipment_id, tof.upstream_shipment_id) AS upstream_shipment_id
        , COALESCE(pof.order_number, tof.order_number) AS order_number
        , COALESCE(pof.order_type, tof.order_type) AS order_type
        , COALESCE(pof.order_id, tof.order_id) AS order_id
        , COALESCE(pof.order_date, tof.order_date) AS order_date
        , CASE
          WHEN pof.order_id IS NULL THEN tof.origin_id
          ELSE pof.origin_id
        END AS origin_id
        , COALESCE(pof.upstream_destination_id, tof.upstream_destination_id) AS midpoint_id
        , COALESCE(tof.destination_id, pof.destination_id) AS destination_id
        , COALESCE(
          tof.downstream_fulfillment_id, pof.downstream_fulfillment_id
        ) AS downstream_fulfillment_id
        , COALESCE(tof.downstream_shipment_id, pof.downstream_shipment_id) AS downstream_shipment_id
      FROM (
        -- purchase order fulfillments
        SELECT
          f1.id AS upstream_fulfillment_id
          , f1.shipment_id AS upstream_shipment_id
          , f1.destination_id AS upstream_destination_id
          , pos.number AS order_number
          , pos.type AS order_type
          , pos.id AS order_id
          , pos.order_date AS order_date
          , v.location_id AS origin_id
          , COALESCE(f2.destination_id, f1.destination_id) AS destination_id
          , COALESCE(f2.id, f1.id) AS downstream_fulfillment_id
          , COALESCE(f2.shipment_id, f1.shipment_id) AS downstream_shipment_id
        FROM {{source('backbone_public', 'fulfillments')}} AS f1
        JOIN {{source('backbone_public', 'orders')}} AS pos ON pos.type = 'PurchaseOrder' AND f1.order_id = pos.id
        LEFT JOIN {{source('backbone_public', 'order_associations')}} AS oa ON pos.id = oa.purchase_order_id
        LEFT JOIN {{source('backbone_public', 'orders')}} AS tos ON oa.transfer_order_id = tos.id
        LEFT JOIN {{source('backbone_public', 'fulfillments')}} AS f2 ON tos.id = f2.order_id
        LEFT JOIN {{source('backbone_public', 'vendors')}} AS v ON pos.vendor_id = v.id
        WHERE f1._fivetran_deleted = FALSE
               AND f2._fivetran_deleted = FALSE
      ) AS pof
      FULL OUTER JOIN (
        -- transfer order fulfillments
        SELECT
          f1.id AS upstream_fulfillment_id
          , f1.shipment_id AS upstream_shipment_id
          , f1.destination_id AS upstream_destination_id
          , tos.number AS order_number
          , tos.type AS order_type
          , tos.id AS order_id
          , tos.created_at AS order_date
          , f1.origin_id
          , COALESCE(f2.destination_id, f1.destination_id) AS destination_id
          , COALESCE(f2.id, f1.id) AS downstream_fulfillment_id
          , COALESCE(f2.shipment_id, f1.shipment_id) AS downstream_shipment_id
        FROM {{source('backbone_public', 'fulfillments')}} AS f1
        JOIN
          {{source('backbone_public', 'orders')}} AS tos ON
            tos.type = 'TransferOrder' AND f1.order_id = tos.id AND f1.origin_id = tos.origin_id
        LEFT JOIN
          {{source('backbone_public', 'fulfillments')}} AS f2 ON
            tos.id = f2.order_id AND f1.destination_id = f2.origin_id
        WHERE f1._fivetran_deleted = FALSE
               AND f2._fivetran_deleted = FALSE
      ) AS tof USING (downstream_fulfillment_id)
    ) AS f ON ri1.fulfillment_id = f.upstream_fulfillment_id
    LEFT JOIN (
      -- receptions
      SELECT
        cr.item_id
        , cr.fulfillment_id
        , SUM(cr.quantity) AS staged_quantity
        , SUM(r.quantity) AS received_quantity
        , MAX(r.updated_at) AS latest_item_logged
        , r.location_id
      FROM {{source('backbone_public', 'component_receivables')}} AS cr
      LEFT JOIN {{source('backbone_public', 'receptions')}} AS r ON cr.id = r.component_receivable_id
      -- receptions by item/fulfillment/location
      GROUP BY cr.item_id, cr.fulfillment_id, r.location_id
    ) AS r ON ri1.item_id = r.item_id AND f.downstream_fulfillment_id = r.fulfillment_id
    JOIN
      required_items AS ri2 ON
        f.downstream_fulfillment_id = ri2.fulfillment_id AND ri2.item_id = ri1.item_id
    LEFT JOIN {{source('backbone_public', 'shipments')}} AS s1 ON f.upstream_shipment_id = s1.id
    LEFT JOIN {{source('backbone_public', 'shipments')}} AS s2 ON f.downstream_shipment_id = s2.id
