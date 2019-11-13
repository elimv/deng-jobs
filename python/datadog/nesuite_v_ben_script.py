import os
import sonder_etl as setl
import pandas as pd


SQL_QUERY = os.path.join(os.path.dirname(__file__),'netsuite_v_ben_alert.sql')
LOG = setl.utils.get_logger(__name__)


# snowflake connection
dwh_snowflake = setl.snow_controller.get_snow_controller('prod_etl', 'production')
dwh_snowflake.get_engine()

def sql_query_parser(query):
	nvb_query = open(query, 'r')
    sql_file = nvb_query.read()
    
    return sql_file


def sonder_sql_data(data_pull): #converts the sonder query into a dataframe
    df_data = pd.DataFrame()
    df_data['booked_date'] = data_pull['booked_date']
    df_data['city'] = data_pull['city']
    df_data['ben_total'] = data_pull['ben_total']
    df_data['ns_total'] = data_pull['ns_total']
    df_data['pct_diff'] = data_pull['pct_diff']

    return df_data


def main():
	data_pull = dwh_snowflake.query_to_df(sql_query_parser(SQL_QUERY))

	for i in data_pull['pct_diff']:
		if i >= float(5.0):
			LOG.info("ALERT. There is greater than a 5 percent difference between Netsuite and BEN values for yesterday's date.")
			exit(1)
		else:
			LOG.info("No significant data discrepancies in today's run.")
			continue


if __name__ == "__main__":
    main()