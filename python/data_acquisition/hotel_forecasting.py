import datetime as dt
import os
import pandas as pd
import numpy as np
#import snowflake.connector
#import s3fs
import boto3
from aws_hook import AwsHook
import pytz
import os
import io
import re
import csv
import time
import json
from dateutil.relativedelta import relativedelta
from sonder_snowflake import SonderSnowflake
# from sonder_etl.snow_controller import get_snow_controller
from datetime import date, datetime

pd.set_option('display.max_columns', 100)

# Seed results - needed to reproduce status re-assignment
np.random.seed(24)

SCHEMA_PATH = os.path.join(os.path.dirname(__file__),
                           'hotel_forecasting.json') 

S3 = boto3.resource('s3')
KALIBRI_BUCKET = S3.Bucket('underwriting-data')

dwh_snowflake = SonderSnowflake(database='dwh',
                                schema='ia_forecasting',
                                user=os.getenv('SNOWFLAKE_USER'),
                                password=os.getenv("SNOWFLAKE_PASSWORD"))

aws_creds = AwsHook().get_credentials(region_name='us-east-1')

def read_file(file_name):
    file = open(file_name, 'r')
    file = file.read()

    return file

json_schema = json.loads(read_file(SCHEMA_PATH)) 
dwh_snowflake.load_csv_from_s3(json_schema,
                                   'underwriting-data',
                                   'hotel_forecasting.csv',
                                   date_format='AUTO',
                                   time_format='AUTO',
                                   compression='NONE')


