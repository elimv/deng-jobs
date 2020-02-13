COPY staging.pricing_history_aggregation(
    snapshot_date,
    unit_id,
    price_date,
    price,
    resolution,
    updated_at
)
from stdin DELIMITER ',' CSV HEADER;