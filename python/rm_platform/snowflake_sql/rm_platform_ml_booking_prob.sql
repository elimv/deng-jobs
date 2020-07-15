select
    snapshot_date,
    target_date,
    property_id,
    unit_id,
    num_bedrooms,
    current_price,
    advertised_price_usd,
    price_multiplier,
    booking_probability,
    fitted_booking_prob,
    dc_slope,
    dc_intercept,
    dc_rvalue,
    status
from {{ rmp_db }}.ml.booking_prob
