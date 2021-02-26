import jinja2
import os
from datetime import datetime
from dengbase.sonder_snowflake import SonderSnowflake
from dengbase.util import Util

from python.utils.get_file_path import get_relative_file_path

LOG = Util.get_logger(__name__)
STAGING_DB = str(os.getenv("STAGING_DB_RMP"))
TARGET_DB = str(os.getenv("RMP_DB")).upper()
DB_SCHEMA = "RDS_SYNC"
TRUNCATE_TABLE_SQL = "TRUNCATE TABLE {} "
INSERT_QUERY_SQL = "INSERT INTO {} ({})"
INSERT_TABLE_SQL = "INSERT INTO {} SELECT *, CURRENT_DATE AS LOAD_DATE FROM {} "
DELETE_CURR_DATE_RECORDS_SQL = "DELETE FROM {} WHERE LOAD_DATE = CURRENT_DATE"
execution_date = datetime.now().strftime("%Y-%m-%d")
dwh_db = str(os.getenv("DWH_DB"))
rmp_db = str(os.getenv("RMP_DB"))
prod_repl_db = str(os.getenv("PROD_REPL_DB"))
GRANT_SQL_RO_GENERAL = "GRANT SELECT ON ALL TABLES IN SCHEMA {}.RDS_SYNC TO ROLE READONLY_GENERAL"


def _read_file(file_path):
    file_path = get_relative_file_path(file_path=file_path, caller_file_path=__file__)
    with open(file_path) as f:
        output = f.read()
    return output


DWH = SonderSnowflake(
    user=os.environ["SNOWFLAKE_USER"],
    password=os.environ["SNOWFLAKE_PASSWORD"],
    warehouse="data_etl",
    account="yq44389.us-east-1",
    role="DATA",
    database=rmp_db,
    schema=DB_SCHEMA,
)

table = [
    {
        "sql_query": "snowflake_sql/active_units_neighborhood.sql",
        "table": "active_units_neighborhood",
    },
    {"sql_query": "snowflake_sql/prod_repl_dashboards_units_derived.sql", "table": "units_derived"},
    {
        "sql_query": "snowflake_sql/rm_platform_airdna_neighborhood.sql",
        "table": "airdna_neighborhood",
    },
    {
        "sql_query": "snowflake_sql/rm_platform_comp_price_ratio_automation.sql",
        "table": "comp_price_ratio_automation",
    },
    {
        "sql_query": "snowflake_sql/rm_platform_automation_blackout_dates.sql",
        "table": "automation_blackout_dates",
    },
    {
        "sql_query": "snowflake_sql/rm_platform_ltr_pricing_limits.sql",
        "table": "ltr_pricing_limits",
    },
    {
        "sql_query": "snowflake_sql/rm_platform_price_velocity_automation.sql",
        "table": "price_velocity_automation",
    },
    {
        "sql_query": "snowflake_sql/rm_platform_occupancy_multiplier.sql",
        "table": "occupancy_multiplier",
    },
    {"sql_query": "snowflake_sql/rategain_hotel_rates.sql", "table": "hotel_rates"},
    {"sql_query": "snowflake_sql/rm_platform_competitive_set.sql", "table": "competitive_set"},
    {"sql_query": "snowflake_sql/rm_platform_compset_historic.sql", "table": "compset_historic"},
    {
        "sql_query": "snowflake_sql/rm_platform_competitive_calendars.sql",
        "table": "competitive_calendars",
    },
    {
        "sql_query": "snowflake_sql/rm_platform_yoy_airdna_occupancy_change.sql",
        "table": "yoy_airdna_occupancy_change",
    },
    {"sql_query": "queries/covid_booking_progress.sql", "table": "covid_booking_progress"},
    {"sql_query": "queries/bldg_br_booking_curve.sql", "table": "bldg_br_booking_curve"},
    {
        "sql_query": "snowflake_sql/rm_platform_availability_change_automation.sql",
        "table": "availability_change_automation",
    },
    {"sql_query": "queries/comparable_hotel_roomtype.sql", "table": "comparable_hotel_roomtype"},
    {
        "sql_query": "snowflake_sql/rm_platform_cbp_by_stay.sql",
        "table": "covid_booking_progress_by_stay",
    },
    {"sql_query": "snowflake_sql/flatbook_rmp_rate_metadata.sql", "table": "rmp_rate_metadata"},
    {"sql_query": "snowflake_sql/rm_platform_price_guardrails.sql", "table": "price_guardrails"},
    {"sql_query": "snowflake_sql/rm_platform_rmp_item_list.sql", "table": "rmp_item_list"},
    {
        "sql_query": "snowflake_sql/rm_platform_yesterday_elasticity_changes.sql",
        "table": "yesterday_elasticity_changes",
    },
]


def main():
    for entry in table:
        query_path = entry["sql_query"]
        table_name = entry["table"].upper()
        staging_table = STAGING_DB + "." + DB_SCHEMA + "." + table_name
        target_table = TARGET_DB + "." + DB_SCHEMA + "." + table_name
        sql_query = jinja2.Template(_read_file(query_path)).render(
            dwh_db=dwh_db, rmp_db=rmp_db, prod_repl_db=prod_repl_db
        )
        truncate_staging_table_sql = TRUNCATE_TABLE_SQL.format(staging_table.upper())
        LOG.info(
            "Starting... "
            + table_name
            + " _env: stg="
            + STAGING_DB
            + " tgt="
            + TARGET_DB
            + " _date:"
            + str(execution_date)
        )
        LOG.info("Executing...  %s", truncate_staging_table_sql)
        DWH.execute(truncate_staging_table_sql)
        LOG.info("Truncated staging table... " + staging_table.upper())
        insert_staging_table_from_query_sql = INSERT_QUERY_SQL.format(
            staging_table.upper(), sql_query
        )
        # LOG.info("Insert to staging table...  %s", insert_staging_table_from_query_sql)
        DWH.execute(insert_staging_table_from_query_sql)
        LOG.info("Inserted into staging table... " + staging_table.upper())
        delete_current_date_records_sql = DELETE_CURR_DATE_RECORDS_SQL.format(target_table.upper())
        LOG.info(
            "Delete CURRENT_DATE records in target table...  %s", delete_current_date_records_sql
        )
        DWH.execute(delete_current_date_records_sql)
        insert_target_table_from_staging_table_sql = INSERT_TABLE_SQL.format(
            target_table.upper(), staging_table.upper()
        )
        LOG.info(
            "Insert records from staging to target...  %s",
            insert_target_table_from_staging_table_sql,
        )
        DWH.execute(insert_target_table_from_staging_table_sql)
        LOG.info(
            "Captured snapshot for "
            + table_name.upper()
            + " for Date: "
            + execution_date
            + " in "
            + target_table.upper()
        )
        LOG.info("Truncate staging table... %s", truncate_staging_table_sql)
        DWH.execute(truncate_staging_table_sql)
        LOG.info("Proceed to next dataset...")
    DWH.execute(GRANT_SQL_RO_GENERAL.format(TARGET_DB))
    LOG.info("All Done")


if __name__ == "__main__":
    main()
