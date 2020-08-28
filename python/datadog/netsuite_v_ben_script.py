import os
import pandas as pd
from dengbase.util import Util
from dengbase.datadog_hook import DatadogHook
from dengbase.sonder_snowflake import SonderSnowflake
from jinja2 import Template

LOG = Util.get_logger(__name__)
SQL_QUERY = os.path.join(os.path.dirname(__file__), 'netsuite_v_ben_alert.sql')
# snowflake connection
DWH_SNOWFLAKE = SonderSnowflake(database='dwh',
                                schema='core_data_models',
                                user=os.getenv('SNOWFLAKE_USER'),
                                password=os.getenv("SNOWFLAKE_PASSWORD"))
DD_HOOK = DatadogHook()
BEN_NS_DIFF_METRIC_NAME = 'revenue.ben.ns.diff'
NS_TOTAL_MERIC_NAME = 'revenue.ns.total'
BEN_TOTAL_METRIC_NAME = 'revenue.ben.total'

DATABASE = os.getenv('DATABASE')


def sql_query_reader(file):
    query = open(file, 'r')
    query = query.read()
    query = Template(query).render(database=DATABASE)
    sql_file = DWH_SNOWFLAKE.execute(query)
    return sql_file


def main():
    data_pull = pd.DataFrame(sql_query_reader(SQL_QUERY))
    if len(data_pull) == 0:
        LOG.info("Query returned 0 rows. Exiting")
        return None
    ns_total_sum = 0
    ben_total_sum = 0
    for index, row in data_pull.iterrows():
        booked_date = row[0]
        city = row[1]
        ben_total = row[2]
        ns_total = row[3]
        channel = row[4]
        item_type = row[5]
        diff = row[6]
        ns_total_sum += ns_total
        ben_total_sum += ben_total

        LOG.info("city: {} channel: {} ben_total: {} ns_total: {}".format(
            city, channel, str(ben_total), str(ns_total)))

        tags = {'channel': channel, 'line_item_type': item_type, 'city': city}
        DD_HOOK.send_metric(BEN_NS_DIFF_METRIC_NAME, abs(diff), tags=tags)

    DD_HOOK.send_metric(BEN_TOTAL_METRIC_NAME, ben_total_sum)
    LOG.info("city: {} channel:{} ben_total_sum:{}".format(
        city, channel, str(ben_total_sum)))
    DD_HOOK.send_metric(NS_TOTAL_MERIC_NAME, ns_total_sum)
    LOG.info("city: {} channel:{} ns_total_sum:{}".format(
        city, channel, str(ns_total_sum)))


if __name__ == "__main__":
    main()
