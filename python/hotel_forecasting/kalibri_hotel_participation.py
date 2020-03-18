import datetime
import io
import os
import pytz
import json
import boto3
import pandas as pd
import numpy as np
import dateutil.relativedelta as relativedelta

from io import StringIO
from aws_hook import AwsHook
from s3_hook import S3Hook
from sonder_snowflake import SonderSnowflake


dwh_snowflake = SonderSnowflake(database='thirdparty',
								schema='kalibri',
								user=os.getenv('SNOWFLAKE_USER'),
								password=os.getenv("SNOWFLAKE_PASSWORD"))




S3 = boto3.client('s3')
S3_resource = boto3.resource('s3')
SCHEMA_PATH = os.path.join(os.path.dirname(__file__),'kalibri_hotel_participation.json')  #table schema
MARKETS_DATA = os.path.join(os.path.dirname(__file__),'markets_data.sql') 
EXISTING_DATA_QUERY = os.path.join(os.path.dirname(__file__),'existing_data_kalibri.sql') 
AWS_CREDS = AwsHook().get_credentials(region_name='us-east-1')
S3_KEY = 'investment_analyst_database/hotel_forecasting/kalibri'
S3_KEY2= 'investment_analyst_database/hotel_forecasting/kalibri/kalibri_hotel_participation.csv'
BUCKET = 'underwriting-data'

collect_files = S3Hook().list_keys(bucket_name=BUCKET,
								prefix='investment_analyst_database/hotel_forecasting/kalibri',
								delimiter='',
								page_size=None,
								max_items=None)

def read_file(file_name):
	file = open(file_name, 'r')
	file = file.read()

	return file


def parse_files():
	s3_keys = []

	for i in collect_files:
		if i.endswith('.xlsx')==True:
				s3_key = i

	s3_object = S3.get_object(Bucket = BUCKET, Key = s3_key)

	df = pd.read_excel(io.BytesIO(s3_object['Body'].read()))
	s3_keys.append(df)

	new_df = pd.concat(s3_keys)
	new_df = pd.DataFrame(new_df)
	

	return new_df


def sql_query_reader(file):
	query = open(file, 'r')
	query = query.read()
	sql_file = dwh_snowflake.execute(query)

	return sql_file



def main():

	#clean data
	pd.set_option('display.max_columns', 30)

	raw_df = parse_files()
	print(raw_df)

	"""rename_dict = {'Comp Set': 'compset_id', 'City': 'city','Property Name':'hotel_name', 'Property ID':'hotel_id'}
	raw_df = raw_df.rename(columns=rename_dict)
	

	del raw_df['Brand']
	del raw_df['Parent Company']
	del raw_df['Rooms']
	del raw_df['Data From']
	del raw_df['Data To']
	del raw_df['Chain Scale']
	del raw_df['Market Name']
	del raw_df['Address']
	del raw_df['Zip Code']
	del raw_df['Latitude']
	del raw_df['Longitude']

	

	markets_dataframe = pd.DataFrame(sql_query_reader(MARKETS_DATA),
		columns=['city','market','state','city_state','country','currency'])

	merged_df  = pd.merge(left=raw_df, right=markets_dataframe, on=['city'], how='left')

	del merged_df['city_state']
	del merged_df['currency']


	#pivot columns into rows
	merged_df = pd.melt(merged_df, id_vars=['hotel_id','compset_id','hotel_name','city','state','market','country'], var_name='response_month')
	del merged_df['value']


	#create table in Snowflake
	json_schema = json.loads(read_file(SCHEMA_PATH))  #converts to a dict
	dwh_snowflake.create_table(json_schema, env="")

	existing_data = pd.DataFrame(sql_query_reader(EXISTING_DATA_QUERY),
		columns=['hotel_id','compset_id','hotel_name','city','state','market','country','response_month'])

	dedupe_columns = ['hotel_id','hotel_name','response_month']

	#prevents duplicate rows from being ingested each quarter since new .xlsx files can repeat data
	final_data_to_load = pd.concat([existing_data, merged_df
									]).drop_duplicates(subset=dedupe_columns,
													   keep='first')

	dwh_snowflake.truncate_table(json_schema)

	csv_buffer = StringIO()
	final_data_to_load.to_csv(csv_buffer, sep=',', index=False)
	S3_resource.Object(BUCKET,
			  S3_KEY2).put(Body=csv_buffer.getvalue())

	# Using aws_hook just to export aws creds as env variables.
	dwh_snowflake.load_csv_from_s3(json_schema,
								   BUCKET,
								   S3_KEY2,
								   aws_key_id=AWS_CREDS[0],
								   aws_secret_key=AWS_CREDS[1],
								   aws_session_token=AWS_CREDS[2],
								   compression='NONE')"""



if __name__ == "__main__":
	main()