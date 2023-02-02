{{
    config(
        materialized="table"
    )
}}



WITH source_table AS (
  SELECT   src.line_item
         , src.snapshot_version
         , src.building
         , src.period
         , src.value AS metric_value
  FROM {{ ref ( 'incr_unit_forecasting_building_rent_schedule')}} AS src
  WHERE src.line_item IN (
          '# of Buildings in Lease'
        , '51101 | Other Expenses'
        , '51101 | Other Expenses [Cash]'
        , '51101 | Rent Abatement'
        , '51101 | Rent Abatement [Cash]'
        , '51101 | Rent to Landlord'
        , '51101 | Rent to Landlord [Cash]'
        , '51102 | Parking Rent to Landlord'
        , '51102 | Parking Rent to Landlord [Cash]'
        , '51103 | Operating Short Term'
        , '51103 | Operating Short Term [Cash]'
        , '51104 | Rent Abatement - Relief'
        , '51104 | Rent Abatement - Relief [Cash]'
        , '51104 | Variable Rent'
        , '51104 | Variable Rent [Cash]'
        , '51105 | Operating FF&E'
        , '51105 | Operating FF&E [Cash]'
        , 'Cash Rent (Directus Extension)'
        , 'Cash Rent (Directus)'
        , 'Cash Rent (Manual Plug)'
        , 'Cash Rent (Monthly)'
        , 'Cash Rent - RevShare'
        , 'FF&E Collection'
        , 'FF&E Collection Due Date'
        , 'FF&E Collection Override Amount'
        , 'Final Cash Rent'
        , 'Final Landlord Payments'
        , 'Final Rent to Landlord'
        , 'Final Rent to Landlord - FF&E'
        , 'Final Rent to Landlord - Parking'
        , 'GAAP Rent'
        , 'Landlord Payments (Directus Extension)'
        , 'Landlord Payments (Directus)'
        , 'Landlord Payments (Manual Plug)'
        , 'Landlord Payments (UW Model)'
        , 'Manual Plug'
        , 'Operating Short Term Rent'
        , 'RevShare Rent'
        , 'Variable Rent'
    )
    AND src.period NOT ilike 'fy%'
    AND src.period NOT ilike 'all%'
)



, pivot_metrics AS (
  SELECT *
  FROM source_table AS src
  PIVOT
  (
    MAX(src.metric_value)
    FOR src.line_item IN (
          '# of Buildings in Lease'
        , '51101 | Other Expenses'
        , '51101 | Other Expenses [Cash]'
        , '51101 | Rent Abatement'
        , '51101 | Rent Abatement [Cash]'
        , '51101 | Rent to Landlord'
        , '51101 | Rent to Landlord [Cash]'
        , '51102 | Parking Rent to Landlord'
        , '51102 | Parking Rent to Landlord [Cash]'
        , '51103 | Operating Short Term'
        , '51103 | Operating Short Term [Cash]'
        , '51104 | Rent Abatement - Relief'
        , '51104 | Rent Abatement - Relief [Cash]'
        , '51104 | Variable Rent'
        , '51104 | Variable Rent [Cash]'
        , '51105 | Operating FF&E'
        , '51105 | Operating FF&E [Cash]'
        , 'Cash Rent (Directus Extension)'
        , 'Cash Rent (Directus)'
        , 'Cash Rent (Manual Plug)'
        , 'Cash Rent (Monthly)'
        , 'Cash Rent - RevShare'
        , 'FF&E Collection'
        , 'FF&E Collection Due Date'
        , 'FF&E Collection Override Amount'
        , 'Final Cash Rent'
        , 'Final Landlord Payments'
        , 'Final Rent to Landlord'
        , 'Final Rent to Landlord - FF&E'
        , 'Final Rent to Landlord - Parking'
        , 'GAAP Rent'
        , 'Landlord Payments (Directus Extension)'
        , 'Landlord Payments (Directus)'
        , 'Landlord Payments (Manual Plug)'
        , 'Landlord Payments (UW Model)'
        , 'Manual Plug'
        , 'Operating Short Term Rent'
        , 'RevShare Rent'
        , 'Variable Rent'
    )
  ) AS pvt (
      snapshot_version
    , building
    , period
    , buildings_in_lease
    , _51101_other_expenses
    , _51101_other_expenses_cash
    , _51101_rent_abatement
    , _51101_rent_abatement_cash
    , _51101_rent_to_landlord
    , _51101_rent_to_landlord_cash
    , _51102_parking_rent_to_landlord
    , _51102_parking_rent_to_landlord_cash
    , _51103_operating_short_term
    , _51103_operating_short_term_cash
    , _51104_rent_abatement_relief
    , _51104_rent_abatement_relief_cash
    , _51104_variable_rent
    , _51104_variable_rent_cash
    , _51105_operating_ffe
    , _51105_operating_ffe_cash
    , cash_rent_directus_extension
    , cash_rent_directus
    , cash_rent_manual_plug
    , cash_rent_monthly
    , cash_rent_revshare
    , ffe_collection
    , ffe_collection_due_date
    , ffe_collection_override_amount
    , final_cash_rent
    , final_landlord_payments
    , final_rent_to_landlord
    , final_rent_to_landlord_ffe
    , final_rent_to_landlord_parking
    , gaap_rent
    , landlord_payments_directus_extension
    , landlord_payments_directus
    , landlord_payments_manual_plug
    , landlord_payments_uw_model
    , manual_plug
    , operating_short_term_rent
    , revshare_rent
    , variable_rent
  )
  ORDER BY snapshot_version, building, period
)


  SELECT
      m.snapshot_version as forecast_versions
    , m.building
    , TO_DATE(m.period, 'YYYY-MM') AS month
    , m.buildings_in_lease::float as buildings_in_lease
    , m._51101_other_expenses::float as _51101_other_expenses
    , m._51101_other_expenses_cash::float as _51101_other_expenses_cash
    , m._51101_rent_abatement::float as _51101_rent_abatement
    , m._51101_rent_abatement_cash::float as _51101_rent_abatement_cash
    , m._51101_rent_to_landlord::float as _51101_rent_to_landlord
    , m._51101_rent_to_landlord_cash::float as _51101_rent_to_landlord_cash
    , m._51102_parking_rent_to_landlord::float as _51102_parking_rent_to_landlord
    , m._51102_parking_rent_to_landlord_cash::float as _51102_parking_rent_to_landlord_cash
    , m._51103_operating_short_term::float as _51103_operating_short_term
    , m._51103_operating_short_term_cash::float as _51103_operating_short_term_cash
    , m._51104_rent_abatement_relief::float as _51104_rent_abatement_relief
    , m._51104_rent_abatement_relief_cash::float as _51104_rent_abatement_relief_cash
    , m._51104_variable_rent::float as _51104_variable_rent
    , m._51104_variable_rent_cash::float as _51104_variable_rent_cash
    , m._51105_operating_ffe::float as _51105_operating_ffe
    , m._51105_operating_ffe_cash::float as _51105_operating_ffe_cash
    , m.cash_rent_directus_extension::float as cash_rent_directus_extension
    , m.cash_rent_directus::float as cash_rent_directus
    , m.cash_rent_manual_plug::float as cash_rent_manual_plug
    , m.cash_rent_monthly::float as cash_rent_monthly
    , m.cash_rent_revshare::float as cash_rent_revshare
    , m.ffe_collection::float as ffe_collection
    , CASE WHEN m.ffe_collection_due_date = ''
    		THEN NULL
    		ELSE m.ffe_collection_due_date::date END as ffe_collection_due_date
    , m.ffe_collection_override_amount::float as ffe_collection_override_amount
    , m.final_cash_rent::float as final_cash_rent
    , m.final_landlord_payments::float as final_landlord_payments
    , m.final_rent_to_landlord::float as final_rent_to_landlord
    , m.final_rent_to_landlord_ffe::float as final_rent_to_landlord_ffe
    , m.final_rent_to_landlord_parking::float as final_rent_to_landlord_parking
    , m.gaap_rent::float as gaap_rent
    , m.landlord_payments_directus_extension::float as landlord_payments_directus_extension
    , m.landlord_payments_directus::float as landlord_payments_directus
    , m.landlord_payments_manual_plug::float as landlord_payments_manual_plug
    , m.landlord_payments_uw_model::float as landlord_payments_uw_model
    , m.manual_plug::float as manual_plug
    , m.operating_short_term_rent::float as operating_short_term_rent
    , m.revshare_rent::float as revshare_rent
    , m.variable_rent::float as variable_rent
  FROM pivot_metrics AS m
  ORDER BY m.snapshot_version, m.building, m.period