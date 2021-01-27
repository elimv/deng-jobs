import boto3
import csv
import dateutil.parser
import io
import json
import logging
import os
import pandas as pd
import re
import time
import uuid
from botocore.exceptions import ClientError
from collections import defaultdict
from dengbase.aws.aws_hook import AwsHook
from dengbase.aws.s3_hook import S3Hook
from dengbase.sonder_snowflake import SonderSnowflake
from io import StringIO

from python.snowflake_default_config import get_snowflake_default_config
from python.utils.get_file_path import get_relative_file_path

snowflake_default_config = get_snowflake_default_config()

SCHEMA_PATH = "ota_reviews_schema.json"  # table schema
S3 = boto3.resource("s3")
BOOKINGCOM_BUCKET = S3.Bucket("bookingcom-data")
S3_HOOK = S3Hook()
S3_CLIENT = boto3.client("s3")
SQL_QUERY = "ota_reviews_sql.sql"
EXISTING_DATA_QUERY = "existing_data_query.sql"
dwh_snowflake = SonderSnowflake(
    database="prod_repl",
    schema="flatbook",
    user=os.getenv("SNOWFLAKE_USER"),
    password=os.getenv("SNOWFLAKE_PASSWORD"),
    role=snowflake_default_config.role,
    warehouse=snowflake_default_config.warehouse,
    account=snowflake_default_config.account,
)

aws_creds = AwsHook().get_credentials(region_name="us-east-1")


def get_bookingcom_files():
    empty_list = []
    for i in BOOKINGCOM_BUCKET.objects.all():
        empty_list.append(i)
    return empty_list


def load_booking_dfs():
    empty_list = []
    for i in get_bookingcom_files():
        i = str(i)
        s3key = i[53:94]
        print(s3key)
        try:
            key = S3_HOOK.read_key(s3key, bucket_name="bookingcom-data")
        except Exception as e:
            print(e)
            continue
        # s3_object = S3_CLIENT.get_object(Bucket='bookingcom-data',Key='%s' % (s3key))
        df = pd.read_csv(io.StringIO(key))
        empty_list.append(df)

        new_df = pd.concat(empty_list)

    return new_df


# snowflake connection
def sql_query_reader(file):
    query = open(file, "r")
    query = query.read()
    sql_file = dwh_snowflake.execute(query)

    return sql_file


def read_file(file_name):
    file = open(file_name, "r")
    file = file.read()

    return file


def main():
    current_timestamp = time.strftime("%Y-%m-%d:%H:%M:%S")

    bookingcom_data = load_booking_dfs()
    bookingcom_data[["reservation_id"]] = bookingcom_data[["reservation_id"]].fillna(
        value=0
    )  # filling in NaN values so type can later be converted
    bookingcom_data[["reservation_id"]] = bookingcom_data[["reservation_id"]].astype(int)

    current_date = time.strftime("%Y-%m-%d")

    bookingcom_data["uuid"] = [str(uuid.uuid4()) for x in range(len(bookingcom_data))]
    bookingcom_data["upload_date"] = [current_date for x in range(len(bookingcom_data))]
    bookingcom_data["updated_timestamp"] = bookingcom_data["last_change_timestamp"]
    bookingcom_data["cleanliness_score"] = bookingcom_data["scoring/clean"]
    bookingcom_data["location_score"] = bookingcom_data["scoring/location"]
    bookingcom_data["value_score"] = bookingcom_data["scoring/value"]
    bookingcom_data["staff_score"] = bookingcom_data["scoring/staff"]
    bookingcom_data["review_title"] = bookingcom_data["content/headline"]
    bookingcom_data["review_language"] = bookingcom_data["content/language_code"]
    bookingcom_data["overall_review_score"] = bookingcom_data["scoring/review_score"]
    bookingcom_data["comfort_score"] = bookingcom_data["scoring/comfort"]
    bookingcom_data["facilities_score"] = bookingcom_data["scoring/facilities"]
    bookingcom_data["country"] = bookingcom_data["reviewer/country_code"]
    bookingcom_data["external_booking_id"] = bookingcom_data["reservation_id"].astype(str)
    bookingcom_data["review_content"] = (
        bookingcom_data["content/positive"] + str(" ") + bookingcom_data["content/negative"]
    )
    bookingcom_data["accuracy_score"] = None
    bookingcom_data["checkin_score"] = None
    bookingcom_data["communication_score"] = None
    bookingcom_data["reviewer_name"] = bookingcom_data["reviewer/name"]
    bookingcom_data["reply_last_change_timestamp"] = bookingcom_data["reply/last_change_timestamp"]
    bookingcom_data["reply_text"] = bookingcom_data["reply/text"]

    del bookingcom_data["last_change_timestamp"]
    del bookingcom_data["scoring/clean"]
    del bookingcom_data["scoring/location"]
    del bookingcom_data["scoring/value"]
    del bookingcom_data["scoring/staff"]
    del bookingcom_data["content/headline"]
    del bookingcom_data["content/language_code"]
    del bookingcom_data["scoring/review_score"]
    del bookingcom_data["scoring/comfort"]
    del bookingcom_data["scoring/facilities"]
    del bookingcom_data["reviewer/country_code"]
    del bookingcom_data["content/negative"]
    del bookingcom_data["content/positive"]
    del bookingcom_data["reviewer/is_genius"]
    del bookingcom_data["reviewer"]
    del bookingcom_data["reviewer/name"]
    del bookingcom_data["reservation_id"]
    del bookingcom_data["url"]
    del bookingcom_data["content"]

    sql_query_path = get_relative_file_path(SQL_QUERY, __file__)
    query_data_pull = pd.DataFrame(
        sql_query_reader(sql_query_path),
        columns=[
            "inquiry_id",
            "unit_id",
            "building_ref",
            "city_id",
            "city",
            "building_id",
            "building_name",
            "country",
            "ota_id",
            "external_booking_id",
            "ota_channel",
        ],
    )

    merged_df = pd.merge(
        bookingcom_data,
        query_data_pull,
        how="left",
        on="external_booking_id",
        left_index=False,
        right_index=False,
        suffixes=("_x", "_y"),
        indicator=False,
        validate=None,
    )

    merged_df["country"] = merged_df["country_y"]
    del merged_df["country_y"]
    del merged_df["country_x"]

    merged_df = merged_df.drop_duplicates("uuid")
    merged_df.loc[merged_df.external_booking_id == "0", "inquiry_id"] = None
    merged_df.loc[merged_df.external_booking_id == "0", "unit_id"] = None
    merged_df.loc[merged_df.external_booking_id == "0", "building_ref"] = None
    merged_df.loc[merged_df.external_booking_id == "0", "city_id"] = None
    merged_df.loc[merged_df.external_booking_id == "0", "city"] = None
    merged_df.loc[merged_df.external_booking_id == "0", "building_id"] = None
    merged_df.loc[merged_df.external_booking_id == "0", "building_name"] = None
    merged_df.loc[merged_df.external_booking_id == "0", "ota_id"] = 13
    merged_df.loc[merged_df.external_booking_id == "0", "ota_channel"] = "booking.com"
    merged_df.loc[merged_df.external_booking_id == "0", "country"] = None

    merged_df = merged_df[
        [
            "uuid",
            "created_timestamp",
            "updated_timestamp",
            "property_id",
            "building_id",
            "building_ref",
            "external_booking_id",
            "unit_id",
            "city_id",
            "city",
            "country",
            "ota_channel",
            "ota_id",
            "review_language",
            "review_title",
            "review_content",
            "cleanliness_score",
            "comfort_score",
            "facilities_score",
            "location_score",
            "staff_score",
            "value_score",
            "accuracy_score",
            "checkin_score",
            "communication_score",
            "overall_review_score",
            "reviewer_name",
            "reply",
            "reply_last_change_timestamp",
            "reply_text",
            "upload_date",
        ]
    ]

    relative_schema_path = get_relative_file_path(SCHEMA_PATH, __file__)
    json_schema = json.loads(read_file(relative_schema_path))  # converts to a dict
    dwh_snowflake.create_table(json_schema, env="")

    existing_data_query_path = get_relative_file_path(EXISTING_DATA_QUERY, __file__)

    existing_data = pd.DataFrame(
        sql_query_reader(existing_data_query_path),
        columns=[
            "uuid",
            "created_timestamp",
            "updated_timestamp",
            "property_id",
            "building_id",
            "building_ref",
            "external_booking_id",
            "unit_id",
            "city_id",
            "city",
            "country",
            "ota_channel",
            "ota_id",
            "review_language",
            "review_title",
            "review_content",
            "cleanliness_score",
            "comfort_score",
            "facilities_score",
            "location_score",
            "staff_score",
            "value_score",
            "accuracy_score",
            "checkin_score",
            "communication_score",
            "overall_review_score",
            "reviewer_name",
            "reply",
            "reply_last_change_timestamp",
            "reply_text",
            "upload_date",
        ],
    )

    dedupe_columns = ["external_booking_id"]

    final_data_to_load = pd.concat([existing_data, merged_df]).drop_duplicates(
        subset=dedupe_columns, keep="last"
    )

    dwh_snowflake.truncate_table(json_schema)

    csv_buffer = StringIO()
    final_data_to_load.to_csv(csv_buffer, sep=",", index=False)
    S3.Object("ota-reviews-data", "bookingcom_data.csv").put(Body=csv_buffer.getvalue())

    # Using aws_hook just to export aws creds as env variables.
    dwh_snowflake.load_csv_from_s3(
        json_schema,
        "ota-reviews-data",
        "bookingcom_data.csv",
        aws_key_id=aws_creds[0],
        aws_secret_key=aws_creds[1],
        aws_session_token=aws_creds[2],
        compression="NONE",
    )


if __name__ == "__main__":
    main()
