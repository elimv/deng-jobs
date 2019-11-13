import os
import sonder_etl as setl
import pandas as pd


SQL_QUERY = os.path.join(os.path.dirname(__file__),'netsuite_v_ben_alert.sql')
LOG = setl.utils.get_logger(__name__)


# snowflake connection
dwh_snowflake = setl.snow_controller.get_snow_controller('prod_etl', 'production')
dwh_snowflake.get_engine()

def sql_query_reader(file):
	nvb_query = open(file, 'r')
	sql_file = nvb_query.read()

	return sql_file


def main():
	data_pull = dwh_snowflake.query_to_df(sql_query_reader(SQL_QUERY))

	for i in data_pull.PCT_DIFF:
		if i >= float(5.0):
			print("ALERT. There is greater than a 5 percent difference between Netsuite and BEN values for yesterday's date.")
			exit(1)


if __name__ == "__main__":
    main()