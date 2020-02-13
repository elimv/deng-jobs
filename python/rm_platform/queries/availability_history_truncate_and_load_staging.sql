BEGIN;
    DELETE FROM availability_history_aggregation WHERE snapshot_date = '{{snapshot_date}}'::timestamp;
    INSERT INTO availability_history_aggregation SELECT * FROM staging.availability_history_aggregation;
COMMIT;