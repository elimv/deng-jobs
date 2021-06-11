UNDERWRITING_DEALS_SQL = """
WITH most_recent_data AS (
    SELECT deal_id
        , extracted_datetime
        , last_updated_datetime
    FROM IDENTIFIER(%s)
    QUALIFY row_number() OVER (
        PARTITION BY deal_id
        ORDER BY extracted_datetime DESC
               , last_updated_datetime DESC
    ) = 1
)
SELECT dim_deal.deal_id
     , city
     , add_time AS deal_add_time
     , building_address
     , link_to_underwriting
     , stage
     , status
     , num_units_deal
     , property_type
     , latitude
     , longitude
     , most_recent_data.extracted_datetime AS most_recent_sheet_extraction_datetime
     , most_recent_data.last_updated_datetime AS most_recent_sheet_updated_datetime
FROM prod_repl.core_data_models.dim_deal
LEFT JOIN most_recent_data
    ON most_recent_data.deal_id = dim_deal.deal_id
WHERE link_to_underwriting LIKE 'https://docs.google.com/spreadsheets/d/%%'
  AND add_time IS NOT NULL
  AND status = 'won'
ORDER BY add_time DESC
"""


CREATE_MONTHLY_CASHFLOWS_TABLE_SQL = """
CREATE TABLE IF NOT EXISTS IDENTIFIER(%s)
(
  deal_id NUMBER(38, 0),
  floorplan NUMBER(38, 0),
  bedroom_count NUMBER(38, 0),
  kitchen_type VARCHAR(32),
  sleep_count NUMBER(38, 0),
  total_units NUMBER(38, 0),
  surface_area_sqft FLOAT,
  month_number NUMBER(38, 0),
  month_start_date DATE,
  building_stabilized_2019_revpar_static FLOAT,
  covid_seasonalized_recovery_revpar_index FLOAT,
  scenario_revpar_index FLOAT,
  inflation_index FLOAT,
  ramp_revpar_index FLOAT,
  building_seasonalized_revpar FLOAT,
  seasonalized_occupancy FLOAT,
  seasonalized_adr FLOAT,
  bookable_days FLOAT,
  length_of_stay FLOAT,
  booked_days FLOAT,
  total_checkouts FLOAT,
  revenue FLOAT,
  currency_symbol VARCHAR(8),
  currency_code VARCHAR(8),
  extracted_datetime DATETIME,
  last_updated_datetime DATETIME
)
"""


CREATE_OVERVIEW_METRICS_TABLE_SQL = """
CREATE TABLE IF NOT EXISTS IDENTIFIER(%s)
(
  deal_id NUMBER(38, 0),
  
  extracted_datetime DATETIME,
  last_updated_datetime DATETIME
)
"""
