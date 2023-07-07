import os
from datetime import date
from dengbase.sonder_snowflake import SonderSnowflake
from typing import List

from python.snowflake_default_config import get_snowflake_default_config

os.environ["CONFIG_ENV"] = "dev"
snowflake_default_config = get_snowflake_default_config()


def main():
    sonder_snowflake = _connect_to_snowflake()
    try:
        results = sonder_snowflake.execute("select current_version()").fetchone()
        print(results[0])

        calendar_missing_cities = _get_missing_cities(
            sonder_snowflake, file_type="calendar_snapshots"
        )
        property_missing_cities = _get_missing_cities(
            sonder_snowflake, file_type="daily_properties"
        )
    finally:
        sonder_snowflake.close()

    if len(calendar_missing_cities) or len(property_missing_cities):
        raise ValueError(
            "The following cities are missing for calendar snapshots in airdna files: {}. "
            "The following cities are missing for property snapshots in airdna files: {} ".format(
                ",".join(calendar_missing_cities), ",".join(property_missing_cities)
            )
        )


def _get_missing_cities(sonder_snowflake: SonderSnowflake, *, file_type: str) -> List[str]:
    today = date.today()
    sql_template = """
            WITH history AS (
              SELECT *
                FROM TABLE('{database}.airdna_monitoring.data_job_history')
              WHERE snapshot_date = '{snapshot_date}')
            SELECT m.name
              FROM history AS h
                RIGHT JOIN TABLE('{database}.airdna_monitoring.markets') AS m
            ON m.name = h.city AND m.file_type = h.file_type
              WHERE m.file_type = '{file_type}' AND h.city IS NULL
        """

    query = sql_template.format(
        database=sonder_snowflake.database, snapshot_date=today, file_type=file_type
    )
    # execute query
    results = sonder_snowflake.execute(query)
    missing_cities = [row[0] for row in results]
    return missing_cities


def _connect_to_snowflake():
    sonder_snowflake = SonderSnowflake(
        user=os.getenv("SNOWFLAKE_USER"),
        password=os.getenv("SNOWFLAKE_PASSWORD"),
        schema="airdna_monitoring",
        database=snowflake_default_config.database,
        account=snowflake_default_config.account,
        role=snowflake_default_config.role,
        warehouse=snowflake_default_config.warehouse,
    )
    return sonder_snowflake


if __name__ == "__main__":
    main()
