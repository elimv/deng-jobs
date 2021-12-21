SELECT deal_id
  , deal_title
  , type
FROM {{ ref('deal_to_opportunity') }}
WHERE (CONTAINS(deal_title, 'expansion') AND type != 'Existing Business')
  OR (CONTAINS(deal_title, 'renegotiation') AND type != 'Renegotiation')
