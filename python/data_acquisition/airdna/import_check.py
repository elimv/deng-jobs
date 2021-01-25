import os
from datetime import datetime
from dengbase.sonder_snowflake import SonderSnowflake

os.environ["CONFIG_ENV"] = "dev"

from python.snowflake_default_config import get_snowflake_default_config

snowflake_default_config = get_snowflake_default_config()

os.environ["CONFIG_ENV"] = "dev"


def main():
    result_list = []

    try:

        sf = SonderSnowflake(
            user=os.getenv("SNOWFLAKE_USER"),
            password=os.getenv("SNOWFLAKE_PASSWORD"),
            schema="airdna_monitoring",
            database=snowflake_default_config.database,
            account=snowflake_default_config.account,
            role=snowflake_default_config.role,
            warehouse=snowflake_default_config.warehouse,
        )

        results = sf.execute("select current_version()").fetchone()
        print(results[0])

        sql = """with history as (
                select * from {}.airdna_monitoring.data_job_history where snapshot_date = '{}')
            select m.name from history as h
            right join {}.airdna_monitoring.markets m
            on m.name = h.city and m.file_type = h.file_type
            where m.file_type = '{}' and h.city is null"""

        today = datetime.now().strftime("%Y-%m-%d")
        cal_query = sql.format(sf.database, today, sf.database, "calendar_snapshots")
        property_query = sql.format(sf.database, today, sf.database, "daily_properties")

        # execute query
        results = sf.execute(cal_query)
        result_list_calendar = [row[0] for row in results]

        results = sf.execute(property_query)
        result_list_property = [row[0] for row in results]

    finally:
        sf.close()

    if len(result_list_calendar) > 0 or len(result_list_property) > 0:
        raise Exception(
            "The following cities are missing for calendar snapshots in airdna files: {}. The following cities are "
            "missing for property snapshots in airdna files: {} ".format(
                ",".join(result_list_calendar), ",".join(result_list_property)
            )
        )


if __name__ == "__main__":
    main()
