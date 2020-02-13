BEGIN;
    DELETE FROM pricing_history_aggregation WHERE snapshot_date = '{{snapshot_date}}'::timestamp;
    INSERT INTO pricing_history_aggregation SELECT * FROM staging.pricing_history_aggregation;
COMMIT;