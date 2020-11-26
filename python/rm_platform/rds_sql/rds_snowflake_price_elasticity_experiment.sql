SELECT
    city_id,
    city,
    building_id,
    building_ref,
    unit_id,
    bedroom_count,
    target_date,
    price,
    from_price,
    snapshot_date
FROM rm_platform.price_elasticity_experiment
WHERE load_date = (SELECT
                    max(load_date) as load_date
                   FROM rm_platform.price_elasticity_experiment)
