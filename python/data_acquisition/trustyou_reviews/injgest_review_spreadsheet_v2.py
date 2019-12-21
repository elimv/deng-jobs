import os
import re
import time
import uuid
import json
import pandas as pd
import dateutil.parser
from io import BytesIO
from s3_hook import S3Hook
from util import Util
from collections import defaultdict
from sonder_snowflake import SonderSnowflake

import sqlalchemy
from snowflake.sqlalchemy import URL
from sqlalchemy import text

SCHEMA_PATH = os.path.join(os.path.dirname(__file__),
                           'trustyou_reviews.json')  #table schema
LOG = Util.get_logger(__name__)


def clean_trustyoureport_data(
        trustyou_raw_data
):  #converts the weekly trustyou report into a dataframe
    clean_data = pd.DataFrame()
    clean_data['date'] = trustyou_raw_data['Date'].apply(
        lambda s: dateutil.parser.parse(s).date())
    clean_data['hotel_name'] = trustyou_raw_data['Hotel Name']
    clean_data['source'] = trustyou_raw_data['Source']
    clean_data['language'] = trustyou_raw_data['Language']
    clean_data['score'] = trustyou_raw_data['Score']
    clean_data['url'] = trustyou_raw_data['URL']
    clean_data['author'] = trustyou_raw_data['Author']
    clean_data['title'] = trustyou_raw_data['Title']
    clean_data['text'] = trustyou_raw_data['Text']
    clean_data['response_text'] = trustyou_raw_data['Response Text']

    return clean_data


def clean_sonderreport_data(
        sonder_data_pull):  #converts the sonder query into a dataframe
    clean_sonder_data = pd.DataFrame()
    clean_sonder_data['unit_id'] = sonder_data_pull['unit_id']
    clean_sonder_data['source'] = sonder_data_pull['source']
    clean_sonder_data['url'] = sonder_data_pull['url']

    return clean_sonder_data


def url_parser(row):  #parses URLs in trustyou report to get "key"
    url = None

    if row['source'] == "Airbnb":
        airbnb_url = row['url'].split("/")
        url = airbnb_url[-1]
    elif row['source'] == "Expedia":
        expedia_url = row['url'][-27:-18]
        url = expedia_url
    elif row['source'] == "homeaway.com" and row['url'].split(
            "/")[2] == "www.homeaway.co.uk" and len(row['url']) == 35:
        homeaway_url1 = row['url'][-9:]
        url = homeaway_url1
    elif row['source'] == "homeaway.com" and row['url'].split(
            "/")[2] == "www.homeaway.co.uk" and len(row['url']) == 34:
        homeaway_url2 = row['url'][-8:]
        url = homeaway_url2
    elif row['source'] == "homeaway.com" and row['url'].split(
            "/")[2] == "www.homeaway.com":
        homeaway_url3 = row['url'][-8:]
        url = homeaway_url3
    elif row['source'] == "Hotels.com":
        hotels_url = row['url'].split("/")
        hotels_url = hotels_url[3]
        url = hotels_url

    return url


def url_parser2(row):  #parses URLs in sonder query to get "key"
    url = None

    if row['source'] == "Airbnb" and len(row['source']) < 44:
        airbnb_url = row['url'].split("/")
        url = airbnb_url[-1]
    elif row['source'] == "Airbnb" and len(row['source'] >= 44):
        airbnb_url2 = row['url'][28:35]
        url = airbnb_url2
    elif row['source'] == "Airbnb" and row['url'].split(
            "/")[2] == "www.airbnb.ca" and len(row['url']) >= 43:
        airbnb_url3 = row['url'].split("/")
        airbnb_url3 = airbnb_url3[-1]
        url = airbnb_url3[0:7]
    elif row['source'] == "Expedia" and len(row['source']) == 45:
        expedia_url = row['url'].split("/")
        url = expedia_url[-1]
    elif row['source'] == "Expedia" and len(row['source']) == 51:
        expedia_url2 = row['url'][24:33]
        url = expedia_url2
    elif row['source'] == "Expedia" and len(row['source']) >= 104:
        expedia_url3 = row['url'][76:85]
        url = expedia_url3
    elif row['source'] == "homeaway.com" and row['url'].split(
            "/")[2] == "www.homeaway.co.uk" and len(row['url']) == 35:
        homeaway_url1 = row['url'][-9:]
        url = homeaway_url1
    elif row['source'] == "homeaway.com" and row['url'].split(
            "/")[2] == "www.homeaway.co.uk" and len(row['url']) == 34:
        homeaway_url2 = row['url'][-8:]
        url = homeaway_url2
    elif row['source'] == "homeaway.com" and row['url'].split(
            "/")[2] == "www.homeaway.com" and len(row['url']) < 64:
        homeaway_url3 = row['url'].split("/")
        url = homeaway_url3[-1]
    elif row['source'] == "homeaway.com" and row['url'].split(
            "/")[2] == "www.homeaway.com" and len(row['url']) >= 64:
        homeaway_url4 = row['url'][41:49]
        url = homeaway_url4

    return url


#parses out building refs from hotel names


def building_ref_parser(trustyou_hotels):
    building_ref_list = []

    for i in trustyou_hotels:
        hotel_split = i.split()
        if i[-1] != ")":
            building_ref_list.append("NULL")
        elif hotel_split[-4] == "-":
            long_building_ref = " ".join(hotel_split[-5:])
            building_ref_list.append(long_building_ref[1:-1])
        else:
            building_refs = " ".join(hotel_split[-3:])
            building_ref_list.append(building_refs[1:-1])
    return building_ref_list


def split_data_frame_into_smaller(
        df, chunk_size=15000
):  #breaks data to be inserted into the final table into chunks that the Snowflake python connector can handle
    list_of_df = list()
    number_chunks = len(df) // chunk_size + 1
    for i in range(number_chunks):
        list_of_df.append(df[i * chunk_size:(i + 1) * chunk_size])
    return list_of_df


def main():

    EXPECTED_COLUMN_NAMES = [
        'date', 'hotel name', 'source', 'language', 'score', 'url', 'author',
        'title', 'text', 'response text'
    ]
    BUCKET_NAME = "sonder-zapier-stage-1"
    DEDUPE_COLUMNS = [
        'unit_id', 'unit_address', 'date', 'source', 'url', 'key', 'author',
        'text'
        # removing the below dedup columns till Nikita gets back to us with updated reports
        # 'hotel_name', 'building_refs',
    ]
    EXPECTED_COLUMN_NAMES = [
        'Date', 'Hotel Name', 'Source', 'Language', 'Score', 'URL', 'Author',
        'Title', 'Text', 'Response Text'
    ]

    datestr = time.strftime("%Y%m%d")
    current_date = time.strftime("%Y-%m-%d")
    units_query = os.path.join(os.path.dirname(__file__), 'units_query.sql')

    sonder_query = open(units_query, 'r')  #pull of URLs from Snowflake
    sql_file = sonder_query.read()
    s3_controller = S3Hook()
    s3_keys = s3_controller.list_keys(BUCKET_NAME,
                                      prefix='trustyou_weekly_report')
    for s3_key in s3_keys:
        if 'done' in s3_key:
            LOG.info("skipping non file in done folder: {}".format(s3_key))
            continue
        if '.xlsx' not in s3_key:
            LOG.info("skipping non .xlsx".format(s3_key))
            continue
        LOG.info("working on file: {}".format(s3_key))
        report = BytesIO()
        s3_controller.download_file(BUCKET_NAME, s3_key, report)
        LOG.info('working on report: {}'.format(report))

        # snowflake connection
        dwh_snowflake = SonderSnowflake(
            user=os.environ['SNOWFLAKE_USER'],
            password=os.environ['SNOWFLAKE_PASSWORD'],
            warehouse='PROD_ETL',
            account='yq44389.us-east-1',
            role='PROD_WRITEREAD',
            database='prod_repl',
            schema='dashboards')

        # fetching data from snowflake
        sonder_data_pull = dwh_snowflake.query_to_df(
            sql_file)  #Sonder SQL query
        sonder_data_pull.columns = map(str.lower, sonder_data_pull.columns)

        sonder_data_pull['key'] = sonder_data_pull.apply(
            lambda row: url_parser2(row), axis=1)

        #reading report
        report_data = report.getvalue().decode('utf-8', 'ignore').split("::")[
            -1]  #splits title of report to get report name
        try:
            trustyou_raw_data = pd.read_excel(report_data,
                                              header=7,
                                              usecols="B:K")
        except Exception:
            last_forward_slash_index = s3_key.rfind('/')
            done_s3_key = s3_key[:last_forward_slash_index] + '/done' + s3_key[
                last_forward_slash_index:]
            s3_controller.copy_object(
                s3_key,
                done_s3_key,
                BUCKET_NAME,
                BUCKET_NAME,
            )
            s3_controller.delete_objects(BUCKET_NAME, s3_key)
            continue
        #trustyou_raw_data.columns = map(str.lower, trustyou_raw_data.columns)
        print("$$$$$$$$$$$$$$$$$$$$$$$$$$$$$$")
        print(trustyou_raw_data.columns)
        print("$$$$$$$$$$$$$$$$$$$$$$$$$$$$$$")

        if not (trustyou_raw_data.columns == EXPECTED_COLUMN_NAMES).all():
            LOG.info("Unexpected Column Names. Format may have changed %s" %
                     trustyou_raw_data.columns)
            exit(1)

        trustyou_hotels = trustyou_raw_data['Hotel Name']

        building_refs = building_ref_parser(trustyou_hotels)

        # Clean up the data and add column for Keys to join on
        clean_data = clean_trustyoureport_data(trustyou_raw_data)
        clean_data['key'] = clean_data.apply(lambda row: url_parser(row),
                                             axis=1)
        clean_data['uuid'] = [
            str(uuid.uuid4()) for x in range(len(clean_data))
        ]
        clean_data.insert(10,
                          "building_refs",
                          building_refs,
                          allow_duplicates=True)
        clean_data['upload_date'] = [
            current_date for x in range(len(clean_data))
        ]

        pd.set_option('display.max_columns', 16)

        sonder_data_pull = sonder_data_pull.drop_duplicates('key')

        # merges trustyou report with results of SQL query
        unit_id_url_map = pd.merge(clean_data,
                                   sonder_data_pull,
                                   how='left',
                                   on='key',
                                   left_index=False,
                                   right_index=False,
                                   suffixes=('_x', '_y'),
                                   indicator=False,
                                   validate=None)

        unit_id_url_map = unit_id_url_map.drop_duplicates('uuid')
        unit_id_url_map['url'] = unit_id_url_map['url_x']
        unit_id_url_map['source'] = unit_id_url_map['source_x']

        #ensures that no unit_id or unit_address is populated for Booking.com links with no key
        unit_id_url_map.loc[unit_id_url_map.source ==
                            "Booking.com", 'unit_id'] = None
        unit_id_url_map.loc[unit_id_url_map.source ==
                            "Booking.com", 'unit_address'] = None

        write_schema = json.loads(Util.read_file(".", SCHEMA_PATH))

        # create table if not exists

        LOG.info("Creating table as %s.%s.%s does not currently exist",
                 write_schema['database'], write_schema['schema'],
                 write_schema['tablename'])
        dwh_snowflake.create_table(table_schema=write_schema,
                                   env="",
                                   if_not_exists=True)

        # Gather the features up in the correct order
        write_column_names = [c[0] for c in write_schema['columns']]
        unit_id_url_map.columns = map(str.lower, unit_id_url_map.columns)
        data_to_load = unit_id_url_map.loc[:, write_column_names]

        LOG.info("Data prepared for writing with shape %s and head:\n%s",
                 data_to_load.shape, data_to_load.head())

        LOG.info("Loading and merging existing records...")
        existing_data = dwh_snowflake.query_to_df(
            "SELECT * FROM %s.%s.%s" %
            (write_schema['database'], write_schema['schema'],
             write_schema['tablename']))

        existing_data.columns = map(str.lower, existing_data.columns)

        final_data_to_load = pd.concat(
            [existing_data,
             data_to_load]).drop_duplicates().reset_index(drop=True)

        LOG.info("starting to dedupe")
        if existing_data.size != 0:
            LOG.info("starting")
            print(existing_data.columns)
            print(final_data_to_load.columns)

            final_data_to_load = existing_data.append(
                final_data_to_load.iloc[::-1]).drop_duplicates(
                    keep='last', subset=DEDUPE_COLUMNS)

        print("&&&&&&&&&&&&&&&&&&&&")
        print(data_to_load.columns)
        print(existing_data.columns)
        print(final_data_to_load.columns)
        print("&&&&&&&&&&&&&&&&&&&&")

        LOG.info("final length being loaded")
        LOG.info(len(final_data_to_load))

        LOG.info("final length being loaded")
        LOG.info(len(existing_data))

        # Append the new data (reversed, date-asc) to the existing data. Drop duplicates, keeping the newest record.

        LOG.info(
            "Merged data prepared for writing with shape %s and head:\n%s",
            final_data_to_load.shape, final_data_to_load.head())

        LOG.info("Drop table ...")
        #dwh_snowflake.truncate_table(write_schema)
        dwh_snowflake.execute(
            "drop table prod_repl.dashboards.TRUSTYOU_REVIEWS")

        LOG.info("Writing new data to table...")

        # Splitting into chunks because can't insert more thatn 16k rows at once
        chunks_to_loads = split_data_frame_into_smaller(final_data_to_load,
                                                        chunk_size=15000)
        # for count, chunk_to_load in enumerate(chunks_to_loads):
        #     LOG.info("Working on chunk {}".format(count))
        #     prod_repl.dashboards.TRUSTYOU_REVIEWS
        #     dwh_snowflake.insert_from_df(chunk_to_load,
        #                                  write_schema,
        #                                  if_exists="replace")
        #     LOG.info("Finished working on  chunk {}".format(count))

        engine = sqlalchemy.create_engine(
            URL(user=os.environ['SNOWFLAKE_USER'],
                password=os.environ['SNOWFLAKE_PASSWORD'],
                warehouse='PROD_ETL',
                account='yq44389.us-east-1',
                role='PROD_WRITEREAD',
                database='prod_repl',
                schema='dashboards'))

        chunks_to_loads[0].to_sql(write_schema['tablename'],
                                  con=engine,
                                  index=False,
                                  schema=write_schema['schema'],
                                  if_exists='append')
        engine.dispose()
        last_forward_slash_index = s3_key.rfind('/')
        done_s3_key = s3_key[:last_forward_slash_index] + '/done' + s3_key[
            last_forward_slash_index:]

        # moving to file to /done/folder
        s3_controller.copy_object(
            s3_key,
            done_s3_key,
            BUCKET_NAME,
            BUCKET_NAME,
        )
        s3_controller.delete_objects(BUCKET_NAME, s3_key)

        LOG.info("All done. Moved {} to {}".format(s3_key, done_s3_key))


if __name__ == "__main__":
    main()
