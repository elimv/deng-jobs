{{
    config(
        materialized="view"
    )
}}


WITH ranked_by_earliest_arrival AS (
  SELECT tor.id
  , tor.created_at
  , tor.updated_at
  , tor.number
  , tor.state
  , tor.user_id
  , tor.netsuite_id
  , tor.destination_id
  , tor.origin_id
  , tor.need_by_date
  , tor.netsuite_status
  , tor.memo
  , tor.approval_status
  , tor.vendor_id
  , tor.order_date
  , tor.netsuite_created_at
  , tor.netsuite_updated_at
  , tor.received_to_netsuite
  , tor.procurement_stage
  , tor.type
  , s.earliest_arrival_at
  , ROW_NUMBER() OVER (PARTITION BY tor.id ORDER BY s.earliest_arrival_at) AS rank
  FROM orders AS tor
  LEFT JOIN {{source('backbone_public', 'fulfillments')}} AS f ON f.order_id = tor.id
  LEFT JOIN {{source('backbone_public', 'shipments')}} AS s ON f.shipment_id = s.id
  WHERE ((tor.type)::text = 'TransferOrder'::text)
)

, fulfillment_locations AS (
  SELECT tor.id
  , tor.origin_id AS to_origin_id
  , tor.destination_id AS to_destination_id
  , f.origin_id AS f_origin_id
  , f.destination_id AS f_destination_id
  FROM {{source('backbone_public', 'orders')}} AS tor
  JOIN {{source('backbone_public', 'fulfillments')}} AS f ON tor.id = f.order_id
  WHERE tor.type::text = 'TransferOrder'::text
  ORDER BY tor.id
)

, midpoint_locations AS (
  SELECT first_leg.id AS order_id
  , first_leg.to_origin_id AS origin_id
  , first_leg.f_origin_id AS midpoint_id
  , first_leg.to_destination_id AS destination_id
  FROM fulfillment_locations AS first_leg
  JOIN fulfillment_locations AS second_leg ON
      first_leg.id = second_leg.id AND first_leg.f_origin_id = second_leg.f_destination_id
)

, transfer_order_fields AS (
  SELECT r.id AS order_id
  , r.type AS order_type
  , r.number
  , r.origin_id
  , m.midpoint_id
  , r.destination_id
  , r.created_at AS order_date
  , r.created_at
  , r.need_by_date
  , r.earliest_arrival_at AS arrival_date
  , NULL::text AS memo
  , NULL::text AS netsuite_id
  , r.user_id
  , r.state
  FROM ranked_by_earliest_arrival AS r
  LEFT JOIN midpoint_locations AS m ON r.id = m.order_id
      AND m.midpoint_id <> m.origin_id
      AND m.midpoint_id <> r.destination_id
  WHERE r.rank = 1
)

, purchase_order_fields AS (
  SELECT por.id AS order_id
  , por.type AS order_type
  , por.number
  , v.location_id AS origin_id
  , NULL::bigint AS midpoint_id
  , por.destination_id
  , por.order_date
  , por.created_at
  , por.need_by_date
  , s.earliest_arrival_at AS arrival_date
  , por.memo
  , por.netsuite_id
  , NULL::bigint AS user_id
  , por.netsuite_status AS state
  FROM orders AS por
  LEFT JOIN {{source('backbone_public', 'vendors')}} AS v ON por.vendor_id = v.id
  LEFT JOIN {{source('backbone_public', 'fulfillments')}} AS f ON f.order_id = por.id
  LEFT JOIN {{source('backbone_public', 'shipments')}} AS s ON f.shipment_id = s.id
  WHERE por.type::text = 'PurchaseOrder'::text
         AND f._fivetran_deleted = FALSE
)

, shipment_states AS (
  SELECT f.order_id
  , ARRAY_AGG(s.state) AS states
  FROM {{source('backbone_public', 'fulfillments')}} AS f
  LEFT JOIN {{source('backbone_public', 'shipments')}} AS s ON f.shipment_id = s.id
  WHERE f._fivetran_deleted = FALSE
  GROUP BY f.order_id
)

, all_orders AS (
  SELECT t.order_id
  , t.order_type
  , t.number
  , t.origin_id
  , t.midpoint_id
  , t.destination_id
  , t.order_date
  , t.created_at
  , t.need_by_date
  , t.arrival_date
  , t.memo
  , t.netsuite_id
  , t.user_id
  , t.state
  FROM transfer_order_fields AS t

  UNION ALL

  SELECT p.order_id
  , p.order_type
  , p.number
  , p.origin_id
  , p.midpoint_id
  , p.destination_id
  , p.order_date
  , p.created_at
  , p.need_by_date
  , p.arrival_date
  , p.memo
  , p.netsuite_id
  , p.user_id
  , p.state
  FROM purchase_order_fields AS p
)


SELECT DISTINCT a.order_id
  , a.order_type
  , a.number
  , a.origin_id
  , a.midpoint_id
  , a.destination_id
  , a.order_date
  , a.created_at
  , a.arrival_date
  , a.need_by_date
  , a.memo
  , a.netsuite_id
  , a.user_id
  , CASE
    WHEN (ARRAY_SIZE(s.states) > 0)
    THEN (ARRAY_TO_STRING(s.states, ', '))
    ELSE a.state
  END AS states
FROM all_orders AS a
LEFT JOIN shipment_states AS s ON a.order_id = s.order_id
