WITH split_bidding_competitors AS (
  SELECT opportunity.deal_id AS deal_id
      , bidding_competitors.value AS bidding_competitor
  FROM {{ ref('deal_to_opportunity') }} AS opportunity
    , LATERAL SPLIT_TO_TABLE(bidding_competitor, ';') AS bidding_competitors
)
SELECT deal_id
  , bidding_competitor
  , COUNT(*) AS number_of_occurences
FROM split_bidding_competitors
GROUP BY deal_id, bidding_competitor
HAVING number_of_occurences > 1
