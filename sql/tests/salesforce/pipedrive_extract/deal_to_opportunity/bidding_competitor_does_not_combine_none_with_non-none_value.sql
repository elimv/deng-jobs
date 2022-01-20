select deal_id
     , bidding_competitor
from {{ ref('deal_to_opportunity') }}
WHERE CONTAINS(bidding_competitor, ';') AND CONTAINS(bidding_competitor, 'None')
