import datetime
import os
import pytz
import json
import boto3
import pandas as pd
import numpy as np
import dateutil.relativedelta as relativedelta

from io import StringIO
from aws_hook import AwsHook
from sonder_snowflake import SonderSnowflake


dwh_snowflake = SonderSnowflake(database='dwh',
								schema='ia_forecasting',
								user=os.getenv('SNOWFLAKE_USER'),
								password=os.getenv("SNOWFLAKE_PASSWORD"))

S3 = boto3.resource('s3')
BASE_DATA = os.path.join(os.path.dirname(__file__), 'unit_level_ttm_revenues_base_query.sql')
EXISTING_DATA_QUERY = os.path.join(os.path.dirname(__file__),'existing_ttm_data.sql')
SCHEMA_PATH = os.path.join(os.path.dirname(__file__),'unit_level_ttm_revenues.json')  #table schema
AWS_CREDS = AwsHook().get_credentials(region_name='us-east-1')
BUCKET_NAME = 'underwriting-data'
S3_KEY = 'investment_analyst_database/unit-revenues/unit_level_ttm_revenues.csv'

def sql_query_reader(file):
	query = open(file, 'r')
	query = query.read()
	sql_file = dwh_snowflake.execute(query)

	return sql_file

def read_file(file_name):
	file = open(file_name, 'r')
	file = file.read()

	return file


def tabulate_unit_ttm_values(df):
	"""
	Compute TTM revpars on a unit level. See comments in the function for explanation.
	Args:
		df (pd.DataFrame): Sonder monthly unit economics data
	Returns:
		pd.DataFrame: Sonder TTM unit economics data with revPARs added
	"""
	# this is hacky: dropping `bookable_days_ttm` bc its removal here makes 
	# for easier naming where it gets regenerated below
	#df = df.drop('bookable_days_ttm', axis=1)

	# sort to facilitate windows partitioned over past 12 rows (months) for unit
	df = df.sort_values(['unit_id', 'month_date']).reset_index(drop=True)

	# rolling 12 mo calculation
	df_units_mo_rolling = (
		df.groupby('unit_id')
		.rolling(window=12, min_periods=1).agg({
			'unadjusted_str_revenue_usd': 'sum',
			'unadjusted_str_revenue_native': 'sum',
			'booked_days': 'sum',
			'deseasonalized_str_revenue_usd': 'sum',
			'deseasonalized_str_revenue_native': 'sum',
			'deramped_str_revenue_usd': 'sum',
			'deramped_str_revenue_native': 'sum',
			'deramped_revpar_usd': 'sum',
			'deramped_revpar_native': 'sum',
			'official_str_revenue_usd': 'sum',
			'official_str_revenue_native': 'sum',
			'official_revpar_usd': 'sum',
			'official_revpar_native': 'sum',
			'fully_adjusted_str_revenue_usd': 'sum',
			'fully_adjusted_str_revenue_native': 'sum',
			'fully_adjusted_revpar_usd': 'sum',
			'fully_adjusted_revpar_native': 'sum',
			'unadjusted_revpar_usd': 'sum',
			'unadjusted_revpar_native': 'sum',
			'deseasonalized_revpar_usd': 'sum',
			'deseasonalized_revpar_native': 'sum',
			'official_bookable_days': 'sum',
			'official_revpar_usd': 'mean',  # average monthly revpar. to be used if bookable_days_ttm < 300
			'official_revpar_native': 'mean',
			'occupancy_rate': 'mean'
			}).reset_index().drop('level_1', axis=1)
	)
	
	# rename to avoid conflict with the non-rolling value
	df_units_mo_rolling = df_units_mo_rolling.rename({'official_revpar_usd': 'average_monthly_revpar_usd_ttm'}, axis=1)
	df_units_mo_rolling = df_units_mo_rolling.rename({'official_revpar_native': 'average_monthly_revpar_native_ttm'}, axis=1)
	
	df = df.join(df_units_mo_rolling, rsuffix='_ttm').drop('unit_id_ttm', axis=1)

	return df
	#df = _compute_revpars(df, suffix='_ttm')

	# Note: what follows is complicated because of how we define TTM revPAR:
	# if bookable_days_ttm >= 300: sum(unadjusted_revenue) / sum(bookable_days)
	#   Note: even if a month has < 7 bookable_days, these days are counted
	# elif bookable_days_ttm < 300: take the average revPAR for months with >= 7 bookable_days
	# From this, you see that the bookable_days accounting is different (in addition to revpar)
	# Perhaps this logic can be simplified.

def calc_ttm_occupancy_rate(df):

	df['occupancy_rate_ttm'] = df['booked_days_ttm'] / df['bookable_days_ttm']

	return df


def main():

	pd.set_option('display.max_columns', 50)

	base_dataframe = pd.DataFrame(sql_query_reader(BASE_DATA),
		columns=[
			'unit_id', 'month_date','building_bed_sleep_id','city', 'br_count','sleeps','availability_start_date',
			'approx_dead_date','currency','booked_days','bookable_days','occupancy_rate','is_live','ramp_month','ramp_index',
			'month','seasonality_index','unadjusted_str_revenue_usd','unadjusted_str_revenue_native','deseasonalized_str_revenue_usd',
			'deseasonalized_str_revenue_native','deramped_str_revenue_usd','deramped_str_revenue_native','fully_adjusted_str_revenue_usd',
			'fully_adjusted_str_revenue_native','bookable_days_ttm','official_bookable_days','official_str_revenue_usd','official_str_revenue_native',
			'unadjusted_revpar_usd','unadjusted_revpar_native','deseasonalized_revpar_usd','deseasonalized_revpar_native','deramped_revpar_usd',
			'deramped_revpar_native','fully_adjusted_revpar_usd','fully_adjusted_revpar_native','official_revpar_usd','official_revpar_native'
		])

	df1 = tabulate_unit_ttm_values(base_dataframe)

	values = {'occupancy_rate_ttm': 0, 'bookable_days_ttm': 0, 'unadjusted_str_revenue_usd_ttm':0, 'unadjusted_str_revenue_native_ttm': 0, 'booked_days_ttm': 0, 
			'deseasonalized_str_revenue_usd_ttm': 0, 'deseasonalized_str_revenue_native_ttm':0, 'deramped_str_revenue_usd_ttm':0,'deramped_str_revenue_native_ttm':0, 
			'deramped_revpar_usd_ttm':0, 'deramped_revpar_native_ttm':0, 'official_str_revenue_usd_ttm':0, 'official_str_revenue_native_ttm':0, 
			'average_monthly_revpar_usd_ttm':0, 'average_monthly_revpar_native_ttm':0,'fully_adjusted_str_revenue_usd_ttm':0, 'fully_adjusted_str_revenue_native_ttm':0,
			'fully_adjusted_revpar_usd_ttm':0, 'fully_adjusted_revpar_native_ttm':0,'unadjusted_revpar_usd_ttm':0, 'unadjusted_revpar_native_ttm':0, 
			'deseasonalized_revpar_usd_ttm':0, 'deseasonalized_revpar_native_ttm':0, 'official_bookable_days_ttm':0, 'occupancy_rate_ttm':0}


	final_df = df1.fillna(value=values)


	del final_df['ramp_month']
	del final_df['ramp_index']
	del final_df['is_live']
	del final_df['month']
	del final_df['seasonality_index']
	del final_df['booked_days']
	del final_df['bookable_days']
	del final_df['unadjusted_str_revenue_usd']
	del final_df['unadjusted_str_revenue_native']
	del final_df['deseasonalized_str_revenue_usd']
	del final_df['deseasonalized_str_revenue_native']
	del final_df['deramped_str_revenue_usd']
	del final_df['deramped_str_revenue_native']
	del final_df['fully_adjusted_str_revenue_usd']
	del final_df['fully_adjusted_str_revenue_native']
	del final_df['official_bookable_days']
	del final_df['official_str_revenue_usd']
	del final_df['official_str_revenue_native']
	del final_df['unadjusted_revpar_usd']
	del final_df['unadjusted_revpar_native']
	del final_df['deseasonalized_revpar_usd']
	del final_df['deseasonalized_revpar_native']
	del final_df['deramped_revpar_usd']
	del final_df['deramped_revpar_native']
	del final_df['fully_adjusted_revpar_usd']
	del final_df['fully_adjusted_revpar_native']
	del final_df['official_revpar_usd']
	del final_df['official_revpar_native']
	del final_df['occupancy_rate']

	final_df = final_df[[
			'unit_id','month_date','building_bed_sleep_id','city','br_count','sleeps','availability_start_date','approx_dead_date','currency',
			'bookable_days_ttm','unadjusted_str_revenue_usd_ttm','unadjusted_str_revenue_native_ttm','booked_days_ttm','deseasonalized_str_revenue_usd_ttm',
			'deseasonalized_str_revenue_native_ttm','deramped_str_revenue_usd_ttm','deramped_str_revenue_native_ttm','deramped_revpar_usd_ttm','deramped_revpar_native_ttm',
			'official_str_revenue_usd_ttm','official_str_revenue_native_ttm','average_monthly_revpar_usd_ttm','average_monthly_revpar_native_ttm',
			'fully_adjusted_str_revenue_usd_ttm','fully_adjusted_str_revenue_native_ttm','fully_adjusted_revpar_usd_ttm','fully_adjusted_revpar_native_ttm',
			'unadjusted_revpar_usd_ttm','unadjusted_revpar_native_ttm','deseasonalized_revpar_usd_ttm','deseasonalized_revpar_native_ttm','official_bookable_days_ttm',
			'occupancy_rate_ttm'
	]]


	json_schema = json.loads(read_file(SCHEMA_PATH))  #converts to a dict
	dwh_snowflake.create_table(json_schema, env="") #creates table in Snowflake


	existing_data = pd.DataFrame(sql_query_reader(EXISTING_DATA_QUERY),
		columns=[
		'unit_id','month_date','building_bed_sleep_id','city','br_count','sleeps','availability_start_date','approx_dead_date','currency',
		'bookable_days_ttm','unadjusted_str_revenue_usd_ttm','unadjusted_str_revenue_native_ttm','booked_days_ttm','deseasonalized_str_revenue_usd_ttm',
		'deseasonalized_str_revenue_native_ttm','deramped_str_revenue_usd_ttm','deramped_str_revenue_native_ttm','deramped_revpar_usd_ttm','deramped_revpar_native_ttm',
		'official_str_revenue_usd_ttm','official_str_revenue_native_ttm','average_monthly_revpar_usd_ttm','average_monthly_revpar_native_ttm',
		'fully_adjusted_str_revenue_usd_ttm','fully_adjusted_str_revenue_native_ttm','fully_adjusted_revpar_usd_ttm','fully_adjusted_revpar_native_ttm',
		'unadjusted_revpar_usd_ttm','unadjusted_revpar_native_ttm','deseasonalized_revpar_usd_ttm','deseasonalized_revpar_native_ttm','official_bookable_days_ttm',
		'occupancy_rate_ttm'
		])

	dedupe_columns = ['unit_id','month_date']


	final_df['month_date'] = pd.to_datetime(
		final_df['month_date'], format='%Y-%m-%d', errors='coerce')

	existing_data['month_date'] = pd.to_datetime(
		existing_data['month_date'], format='%Y-%m-%d', errors='coerce')

	final_data_to_load = pd.concat([existing_data, final_df
									]).drop_duplicates(subset=dedupe_columns,
													   keep='last')

	dwh_snowflake.truncate_table(json_schema)

	csv_buffer = StringIO()
	final_data_to_load.to_csv(csv_buffer, sep=',', index=False)
	S3.Object(BUCKET_NAME,
			  S3_KEY).put(Body=csv_buffer.getvalue())

	# Using aws_hook just to export aws creds as env variables.
	dwh_snowflake.load_csv_from_s3(json_schema,
								   BUCKET_NAME,
								   S3_KEY,
								   #aws_key_id=AWS_CREDS[0],
								   #aws_secret_key=AWS_CREDS[1],
								   #aws_session_token=AWS_CREDS[2],
								   compression='NONE')



if __name__ == "__main__":
	main()