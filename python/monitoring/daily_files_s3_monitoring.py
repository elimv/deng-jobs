import os
import json
import boto3
from dengbase import table_schema
from datetime import datetime, timedelta
from botocore.exceptions import ClientError
from dengbase.sonder_snowflake import SonderSnowflake
from jinja2 import Template

s3 = boto3.resource('s3')
DATABASE = os.getenv('TARGET_DATABASE')


check_date = (datetime.now() - timedelta(1)).strftime('%Y-%m-%d')
raw_bucket = 'airdna-data-feed'
datalake_bucket = 'sonder-ds-datalake'
DWH = SonderSnowflake(user=os.environ['SNOWFLAKE_USER'],
                      password=os.environ['SNOWFLAKE_PASSWORD'],
                      warehouse='data_etl',
                      account='yq44389.us-east-1',
                      role='DWH_WRITEREAD',
                      database=DATABASE,
                      schema='demand360')

AWS_REGION = 'us-east-1'
SUBJECT = 'AirDNA Daily Feed File Counts'
SENDER = 'Sonder Data <no_reply@sonder.com>'
RECIPIENT = 'noelle.li@sonder.com'
CHARSET = 'UTF-8'
SES_CLIENT = boto3.client('ses', region_name=AWS_REGION)

with open('resources/city_list.json') as f:
    current_cities = set(json.load(f)['current_markets'])


def read_file(dir_path, file_name):
    with open("{}/{}".format(dir_path, file_name)) as f:
        output = f.read()
    return output


def table_prep():
    dir_path = os.path.dirname(os.path.realpath(__file__))

    tm = Template(read_file(dir_path, 'monitoring_table_schemas/daily_s3_file_counts.json'))
    rendered_str = tm.render(database=DATABASE)
    schema_json = json.loads(rendered_str)

    DWH.create_table(schema_json, env="", if_not_exists=True)

    clean_up_query = """
    delete from {schema}.{table} where report_date = DATEADD(day, -1, CURRENT_DATE)
    """.format(schema=schema_json['schema'], table=schema_json['tablename'])

    DWH.execute(clean_up_query)


def insert_data(file_type, file_count, missing):
    insert_query = """
    insert into airdna_monitoring.daily_s3_file_counts(file_name, file_count, missing_market, report_date)
    select $1, $2, parse_json($3), $4 from
    values ('{file_name}', {file_count}, $${missing_market}$$, '{report_date}')
    """.format(file_name=file_type,
               file_count=file_count,
               missing_market=missing,
               report_date=check_date)
    print(insert_query)
    DWH.execute(insert_query)


def check_files(file_type, bucket, prefix_filter, file_filter=None):
    bucket = s3.Bucket(bucket)
    objs = bucket.objects.filter(Prefix=prefix_filter)
    if file_filter:
        res = [
            obj.key for obj in objs
            if file_filter in obj.key and check_date in obj.key
        ]
    else:
        res = [obj.key for obj in objs if check_date in obj.key]

    file_count = len(res)
    missing = []
    cities = set()
    for each in res:
        file_name = each.split("/")[-1]
        city = file_name.split("_")[1]
        cities.add(city)
    missing = list(current_cities - cities)

    insert_data(file_type, file_count, missing)


def main():
    table_prep()
    check_files('daily_calenader_drop_off', raw_bucket, 'Raw_data_stream_dc',
                '_forward_')
    check_files('daily_properties_drop_off', raw_bucket, 'Raw_data_stream_dc',
                '_property_extended_')
    check_files(
        'daily_calendars_datalake', datalake_bucket,
        'datalake-dev/airdna/daily_calendars_new/report_date=' + check_date)
    check_files(
        'daily_properties_datalake', datalake_bucket,
        'datalake-dev/airdna/daily_properties_new/report_date=' + check_date)


if __name__ == '__main__':
    main()
