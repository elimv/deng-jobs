import os
from sonder_snowflake import SonderSnowflake
import pandas as pd


SQL_QUERY = os.path.join(os.path.dirname(__file__),'netsuite_v_ben_alert.sql')
LOG = setl.utils.get_logger(__name__)


# snowflake connection
dwh_snowflake = SonderSnowflake(database='dwh', schema = 'core_data_models')

def sql_query_reader(file):
	nvb_query = open(file, 'r')
	sql_file = nvb_query.read()

	return sql_file


def main():
	data_pull = sql_query_parser(sql_file)
	for i in data_pull.pct_diff:
		if i < float(5.0) and i > float(-5.0):
			continue
		else:
			test_dict = dict(zip(data_pull.city, data_pull.pct_diff))
			for k,v in test_dict.items():
				if v >= 5.0 or v <= -5.0:
					print(k,v)
			raise ValueError("ALERT. There is greater than a 5 percent difference between Netsuite and BEN values for yesterday's date.")


if __name__ == "__main__":
    main()