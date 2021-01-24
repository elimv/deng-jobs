import json
import os
import sys
from dengbase import table_schema
from dengbase.sonder_snowflake import SonderSnowflake
from jinja2 import Template

from python.utils.get_file_path import get_relative_file_path

DATABASE = os.getenv("TARGET_DATABASE")

DWH = SonderSnowflake(
    user=os.environ["SNOWFLAKE_USER"],
    password=os.environ["SNOWFLAKE_PASSWORD"],
    warehouse="data_etl",
    account="yq44389.us-east-1",
    role="DATA",
    database=DATABASE,
    schema="demand360",
)

daily_queries = [
    "daily_calendars_metrics",
    "daily_calendars_property_counts",
    "daily_properties_property_counts",
]

monthly_queries = [
    "extended_properties_property_counts",
    "historic_bookings_metrics",
    "historic_bookings_property_counts",
    "monthly_performance_property_counts",
]


def _read_file(dir_path, file_name):
    file_path = f"{dir_path}/{file_name}"
    file_path = get_relative_file_path(file_path=file_path, caller_file_path=__file__)

    with open(file_path) as f:
        output = f.read()
    return output


def table_prep(query_alias, monthly=False):
    tm = Template(_read_file("monitoring_table_schemas", f"{query_alias}.json"))
    rendered_str = tm.render(database=DATABASE)
    schema_json = json.loads(rendered_str)

    schema = table_schema.TableSchema.from_dict(schema_json)

    DWH.create_table(schema_json, env="", if_not_exists=True)

    if monthly:
        date_field = "date_trunc('MONTH', CURRENT_DATE)"
    else:
        date_field = "DATEADD(day, -1, CURRENT_DATE)"

    clean_up_query = """
    delete from {schema}.{table} where report_date >= {date_field}
    """.format(
        schema=schema.schema, table=schema.tablename, date_field=date_field
    )

    print(clean_up_query)
    DWH.execute(clean_up_query)


def query_monitor_data(query_alias):
    query = get_relative_file_path("monitoring_queries", f"{query_alias}.json")
    print(query)
    DWH.execute(query)


if __name__ == "__main__":
    arvgs = sys.argv
    monthly = arvgs[1] if len(arvgs) > 1 else False
    queries = monthly_queries if monthly else daily_queries
    for query_alias in queries:
        table_prep(query_alias, monthly)
        query_monitor_data(query_alias)
