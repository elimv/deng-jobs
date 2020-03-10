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
from sonder_snowflake import SonderSnowflake


dwh_snowflake = SonderSnowflake(database='dwh',
								schema='ia_forecasting',
								user=os.getenv('SNOWFLAKE_USER'),
								password=os.getenv("SNOWFLAKE_PASSWORD"))


S3 = boto3.client('s3')
S3_resource = boto3.resource('s3')
SCHEMA_PATH = os.path.join(os.path.dirname(__file__),'str_hotel_participation.json')  #table schema
MARKETS_DATA = os.path.join(os.path.dirname(__file__),'markets_data.sql') 
EXISTING_DATA_QUERY = os.path.join(os.path.dirname(__file__),'existing_data.sql') 
AWS_CREDS = AwsHook().get_credentials(region_name='us-east-1')
S3_KEY = 'investment_analyst_database/hotel_forecasting/new_data'
S3_KEY2= 'investment_analyst_database/hotel_forecasting/new_data/str_hotel_participation.csv'
BUCKET = 'underwriting-data'

def read_file(file_name):
	file = open(file_name, 'r')
	file = file.read()

	return file

def get_files():
	keys = []
	needed_keys = S3.list_objects_v2(Bucket=BUCKET,
									Prefix = S3_KEY)
	for i in needed_keys['Contents']:
		keys.append(i)

	return keys


def parse_files():
	s3_keys = []

	for i in get_files():
		i = str(i)
		if i[83:87] == 'xlsx':
			s3_key = i[9:87]

	s3_object = S3.get_object(Bucket=BUCKET,
                                         Key='%s' % (s3_key))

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

	raw_df['compset_id'] = raw_df['Group Name']
	raw_df['city'] = raw_df['PropCity']
	raw_df['hotel_name'] = raw_df['PropName']
	raw_df['state'] = raw_df['PropState']
	raw_df['hotel_id'] = raw_df['CensusID']

	del raw_df['CensusID']
	del raw_df['Group Name']
	del raw_df['PropCity']
	del raw_df['PropZip']
	del raw_df['PropName']
	del raw_df['PropAffDate']
	del raw_df['PropOpenDate']
	del raw_df['PropClass']
	del raw_df['PropRooms']
	del raw_df['PropState']

	markets_dataframe = pd.DataFrame(sql_query_reader(MARKETS_DATA),
		columns=['city','market','state','city_state','country','currency','used_by_ym','used_by_ia'])

	merged_df  = pd.merge(left=raw_df, right=markets_dataframe, on=['city','state'], how='left')

	del merged_df['used_by_ia']
	del merged_df['used_by_ym']
	del merged_df['city_state']
	del merged_df['currency']


	merged_df = merged_df[['hotel_id', 'compset_id','hotel_name','city','state','market','country',
				'201710','201711','201712','201801','201802','201803','201804','201805',
				'201806','201807','201808','201809','201810','201811','201812',
				'201901','201902','201903','201904','201905','201906','201907',
				'201908','201909']]


	#pivot columns into rows
	merged_df = pd.melt(merged_df, id_vars=['hotel_id','compset_id','hotel_name','city','state','market','country'], var_name='response_month')
	del merged_df['value']

	#create table in Snowflake
	json_schema = json.loads(read_file(SCHEMA_PATH))  #converts to a dict
	dwh_snowflake.create_table(json_schema, env="")

	existing_data = pd.DataFrame(sql_query_reader(EXISTING_DATA_QUERY),
		columns=['hotel_id','compset_id','hotel_name','city','state','market','country','response_month'])

	dedupe_columns = ['hotel_id','hotel_name','response_month']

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
								   compression='NONE')



if __name__ == "__main__":
	main()