
WITH all_values AS (
  SELECT DISTINCT
      value AS value_field
  FROM {{ ref('deal_to_opportunity') }}, LATERAL SPLIT_TO_TABLE(bidding_competitor, ',')
)
SELECT value_field
FROM all_values
WHERE value_field NOT IN (
'Accor hotels'
,'Bemate.com'
,'Casai'
,'Churchill Living'
,'Common'
,'Cosi'
,'Domio'
,'Evolve'
,'Hilton'
,'Hyatt'
,'Kasa'
,'LimeHome'
,'Locale'
,'Lyric'
,'Marriot'
,'Mint House'
,'None'
,'Owner-operated airbnb'
,'Owner-operated hotel'
,'Oyo'
,'Pillow'
,'Selina'
,'Sojourn Hospitality'
,'StayAlfred'
,'Stay Heirloom'
,'Synergy'
,'The Guild'
,'Unknown'
,'Virgin Hotel Group'
,'Wanderjaunt'
,'WeWork'
,'Wyndham'
)
