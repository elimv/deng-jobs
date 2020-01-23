import os
import pandas as pd
from util import Util
from datadog_hook import DatadogHook
from sonder_snowflake import SonderSnowflake

LOG = Util.get_logger(__name__)
SQL_QUERY = os.path.join(os.path.dirname(__file__), 'netsuite_v_ben_alert.sql')
# snowflake connection
DWH_SNOWFLAKE = SonderSnowflake(database='dwh',
                                schema='core_data_models',
                                user=os.getenv('SNOWFLAKE_USER'),
                                password=os.getenv("SNOWFLAKE_PASSWORD"))
DD_HOOK = DatadogHook()
METRIC_NAME = 'revenue.ben.ns.diff'
MAX_DIFF = 5.0


def sql_query_reader(file):
    query = open(file, 'r')
    query = query.read()
    sql_file = DWH_SNOWFLAKE.execute(query)

    return sql_file


def is_there_discrepancy_between_revenue(diff):
    if diff < float(MAX_DIFF) and diff > float(-MAX_DIFF):
        return False
    else:
        return True


def main():
    data_pull = pd.DataFrame(sql_query_reader(SQL_QUERY))

    for index, row in data_pull.iterrows():
        booked_date = row[0]
        city = row[1]
        ben_total = row[2]
        ns_total = row[3]
        channel = row[4]
        item_type = row[5]
        diff = row[6]

        if is_there_discrepancy_between_revenue(diff):
            tags = {
                'channel': channel,
                'line_item_type': item_type,
                'city': city
            }
            #DD_HOOK.send_metric(METRIC_NAME, abs(diff), tags=tags)
            LOG.info(
                "Descrepancy between revenue found. Sent metric to datadog. booked_date: {} city: {} ben_total: {} ns_total: {} item_type: {} diff: {}"
                .format(booked_date, city, ben_total, ns_total, item_type,
                        diff))


if __name__ == "__main__":
    main()
