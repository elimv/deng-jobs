{{
    config(
        materialized="view"
    )
}}

WITH on_hand_balance AS (
  SELECT lh.parent_id AS destination_id
         , balances.item_id
  , SUM(balances.quantity) AS quantity
  FROM {{source('backbone_public', 'balances')}} AS balances
  JOIN {{source('backbone_public', 'locations')}} AS l ON l.id = balances.location_id
  JOIN {{source('backbone_public', 'location_hierarchies')}} AS lh ON lh.child_id = l.id
  WHERE balances.type = 'OnHandBalance' AND l.quarantine = false
         AND l._fivetran_deleted = FALSE
     AND lh._fivetran_deleted = FALSE
  GROUP BY 1, 2
)

, bundles AS (
  SELECT i.id AS item_id
         , dohb.destination_id
  , dohb.quantity AS quantity
  FROM {{source('backbone_public', 'items')}} AS i
  JOIN on_hand_balance AS dohb ON dohb.item_id = i.id
  WHERE i.type = 'Bundle'
         AND i._fivetran_deleted = FALSE
)

, product_component AS (
  SELECT parent_items.id AS product_id
         , ih.child_id AS component_id
  , COUNT(ih.child_id) OVER (PARTITION BY parent_items.id) AS components_count
  , child_items.required_quantity AS component_required_quantity
                     FROM (({{source('backbone_public', 'item_hierarchies')}} AS ih
                       JOIN {{source('backbone_public', 'items')}} AS parent_items ON ((parent_items.id = ih.parent_id)))
                       JOIN {{source('backbone_public', 'items')}} AS child_items ON ((child_items.id = ih.child_id)))
  WHERE
     (parent_items.type)::text = 'Product'::text
    AND ((child_items.type)::text = 'Component'::text)
    AND ih._fivetran_deleted = FALSE
    AND parent_items._fivetran_deleted = FALSE
    AND child_items._fivetran_deleted = FALSE


)

, product_component_balance AS (

  SELECT pc.product_id AS item_id
         , dohb.destination_id
  , MIN(dohb.quantity / pc.component_required_quantity) AS quantity
  FROM product_component AS pc
  JOIN on_hand_balance AS dohb ON dohb.item_id = pc.component_id
  GROUP BY pc.product_id, dohb.destination_id, pc.components_count
  HAVING (COUNT(pc.component_id) = pc.components_count)

)

, current_quantities AS
(
  SELECT b.item_id
         , b.destination_id
  , b.quantity
  FROM bundles AS b
  UNION
  SELECT pc.item_id
         , pc.destination_id
  , pc.quantity
  FROM product_component_balance AS pc
)

, receivables_order AS
(

  SELECT r.item_id
         , COALESCE(f.origin_id, tor.origin_id) AS destination_id
    , SUM(r.quantity) AS quantity
  FROM {{source('backbone_public', 'receivables')}} AS r
  JOIN {{source('backbone_public', 'orders')}} AS tor ON tor.id = r.order_id AND tor.type = 'TransferOrder'
  LEFT JOIN {{source('backbone_public', 'fulfillments')}} AS f ON f.order_id = tor.id
  LEFT JOIN {{source('backbone_public', 'shipments')}} AS s ON s.id = f.shipment_id
  WHERE (s.state IS NULL OR LOWER(s.state) IN ('draft', 'pending', 'ready_to_ship'))
    AND r.deleted_at IS NULL
    AND r.cancelled = FALSE
    AND tor.state NOT IN ('cancelled', 'shipped')
    AND tor.type = 'TransferOrder'
  GROUP BY 1, 2

)

SELECT DISTINCT
  c.item_id AS item_id
  , c.destination_id AS destination_id
  , c.quantity AS quantity
  , COALESCE(r.quantity, 0) AS reserved_quantity
  , (c.quantity - COALESCE(r.quantity, 0)) AS available_quantity
FROM current_quantities AS c
LEFT JOIN receivables_order AS r
  ON r.item_id = c.item_id
     AND r.destination_id = c.destination_id
