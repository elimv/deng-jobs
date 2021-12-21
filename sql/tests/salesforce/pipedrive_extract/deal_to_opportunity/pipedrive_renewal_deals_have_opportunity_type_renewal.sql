WITH active_deals AS (
  SELECT id AS deal_id
    , custom_renewal_ AS renewal
  FROM {{ source('pipedrive', 'deal_history') }}
  WHERE _fivetran_active = TRUE
)
SELECT *
FROM active_deals
LEFT JOIN {{ ref('deal_to_opportunity') }} AS opportunities
  ON active_deals.deal_id = opportunities.deal_id
WHERE active_deals.renewal = 'yes'
  AND opportunities.type != 'Renewal'
