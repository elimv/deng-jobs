CREATE OR REPLACE VIEW  order_items COPY GRANTS AS 


WITH required_items AS (
  SELECT fi.fulfillment_id
  , fi.item_id
  , COUNT(*) AS quantity
  FROM fulfillment_items AS fi
  GROUP BY fi.fulfillment_id, fi.item_id
)


, receivables AS
(

  SELECT cr.item_id
  , cr.fulfillment_id
  , r.location_id

  , SUM(cr.quantity) AS staged_quantity
  , SUM(r.quantity) AS received_quantity

  FROM component_receivables AS cr
  LEFT JOIN receptions AS r ON cr.id = r.component_receivable_id
  GROUP BY 1, 2, 3
)

, transfer_orders AS (
  SELECT f1.id AS upstream_fulfillment_id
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
  FROM fulfillments AS f1
  JOIN
    orders AS tos ON
      f1.order_id = tos.id AND f1.origin_id = tos.origin_id AND tos.type = 'TransferOrder'
  LEFT JOIN fulfillments AS f2 ON tos.id = f2.order_id AND f1.destination_id = f2.origin_id

)

, purchase_order AS
(
  SELECT f1.id AS upstream_fulfillment_id
  , f1.shipment_id AS upstream_shipment_id
  , f1.destination_id AS upstream_destination_id
  , pos.number AS order_number
  , pos.type AS order_type
  , pos.id AS order_id
  , pos.order_date
  , v.location_id AS origin_id
  , COALESCE(f2.destination_id, f1.destination_id) AS destination_id
  , COALESCE(f2.id, f1.id) AS downstream_fulfillment_id
  , COALESCE(f2.shipment_id, f1.shipment_id) AS downstream_shipment_id
  FROM fulfillments AS f1
  JOIN orders AS pos ON f1.order_id = pos.id AND pos.type = 'PurchaseOrder'
  LEFT JOIN order_associations AS oa ON pos.id = oa.purchase_order_id
  LEFT JOIN orders AS tos ON oa.transfer_order_id = tos.id
  LEFT JOIN fulfillments AS f2 ON tos.id = f2.order_id
  LEFT JOIN vendors AS v ON pos.vendor_id = v.id

)


, fulfillment_details AS
(
  SELECT
    COALESCE(pof.upstream_fulfillment_id, tof.upstream_fulfillment_id) AS upstream_fulfillment_id
    , COALESCE(pof.upstream_shipment_id, tof.upstream_shipment_id) AS upstream_shipment_id
    , COALESCE(pof.order_number, tof.order_number) AS order_number
    , COALESCE(pof.order_type, tof.order_type) AS order_type
    , COALESCE(pof.order_id, tof.order_id) AS order_id
    , COALESCE((pof.order_date)::timestamp without time zone, tof.order_date) AS order_date
    , CASE
       WHEN (pof.order_id IS NULL) THEN tof.origin_id
       ELSE pof.origin_id
 END AS origin_id
    , COALESCE(pof.upstream_destination_id, tof.upstream_destination_id) AS midpoint_id
    , COALESCE(tof.destination_id, pof.destination_id) AS destination_id
    , COALESCE(
       tof.downstream_fulfillment_id, pof.downstream_fulfillment_id
    ) AS downstream_fulfillment_id
    , COALESCE(tof.downstream_shipment_id, pof.downstream_shipment_id) AS downstream_shipment_id
  FROM
    purchase_order AS pof
  FULL JOIN transfer_orders AS tof ON pof.downstream_fulfillment_id = tof.downstream_fulfillment_id

)

--select * from fulfillment_details
SELECT DISTINCT
  ri1.item_id
  , f.upstream_fulfillment_id
  , s1.id AS upstream_shipment_id
  , COALESCE(s1.state, 'placed'::character varying) AS upstream_shipment_state
  , f.order_number
  , f.order_type
  , f.order_id
  , f.origin_id
  , CASE
     WHEN (f.midpoint_id = f.destination_id) THEN NULL::bigint
     ELSE f.midpoint_id
  END AS midpoint_id
  , f.destination_id
  , f.order_date
  , f.downstream_fulfillment_id
  , s2.earliest_arrival_at AS arrival_date
  , s2.id AS downstream_shipment_id
  , s2.state AS downstream_shipment_state
  , ri2.quantity AS required_quantity
  , r.received_quantity
  , r.location_id AS reception_location_id
FROM required_items AS ri1
JOIN fulfillment_details AS f ON ri1.fulfillment_id = f.upstream_fulfillment_id
LEFT JOIN
  receivables AS r ON ri1.item_id = r.item_id AND f.downstream_fulfillment_id = r.fulfillment_id
JOIN
  required_items AS ri2 ON
    f.downstream_fulfillment_id = ri2.fulfillment_id AND ri2.item_id = ri1.item_id
LEFT JOIN shipments AS s1 ON f.upstream_shipment_id = s1.id
LEFT JOIN shipments AS s2 ON f.downstream_shipment_id = s2.id
