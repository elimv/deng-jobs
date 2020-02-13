COPY staging.availability_history_aggregation(
    snapshot_date,
    unit_id,
    target_date,
    availability_status,
    resolution
)
from stdin DELIMITER ',' CSV HEADER;