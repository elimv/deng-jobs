import boto3
import datetime
import dateutil.relativedelta as relativedelta
import io
import json
import numpy as np
import os
import pandas as pd
import pytz
from dengbase.aws.aws_hook import AwsHook
from dengbase.aws.s3_hook import S3Hook
from dengbase.sonder_snowflake import SonderSnowflake
from io import StringIO

from python.snowflake_default_config import get_snowflake_default_config

snowflake_default_config = get_snowflake_default_config()

dwh_snowflake = SonderSnowflake(
    database="thirdparty",
    schema="kalibri",
    user=os.getenv("SNOWFLAKE_USER"),
    password=os.getenv("SNOWFLAKE_PASSWORD"),
    role=snowflake_default_config.role,
    warehouse=snowflake_default_config.warehouse,
    account=snowflake_default_config.account,
)


S3 = boto3.client("s3")
S3_resource = boto3.resource("s3")
SCHEMA_PATH = os.path.join(
    os.path.dirname(__file__), "kalibri_hotel_participation.json"
)  # table schema
MARKETS_DATA = os.path.join(os.path.dirname(__file__), "markets_data.sql")
EXISTING_DATA_QUERY = os.path.join(os.path.dirname(__file__), "existing_data_kalibri.sql")
AWS_CREDS = AwsHook().get_credentials(region_name="us-east-1")
S3_KEY = "investment_analyst_database/hotel_forecasting/kalibri"
S3_KEY2 = "{}/kalibri_hotel_participation.csv".format(S3_KEY)
BUCKET = "underwriting-data"
FINAL_COLUMNS = [
    "hotel_id",
    "compset_id",
    "hotel_name",
    "city",
    "state",
    "market",
    "country",
    "response_month",
]

collect_files = S3Hook().list_keys(
    bucket_name=BUCKET, prefix=S3_KEY, delimiter="", page_size=None, max_items=None
)


def read_file(file_name):
    file = open(file_name, "r")
    file = file.read()

    return file


def parse_files():
    s3_keys = []

    for i in collect_files:
        if i.endswith(".xlsx"):
            s3_key = i

            s3_object = S3.get_object(Bucket=BUCKET, Key=s3_key)

            df = pd.read_excel(io.BytesIO(s3_object["Body"].read()))
            s3_keys.append(df)

    new_df = pd.concat(s3_keys)
    new_df = pd.DataFrame(new_df)

    return new_df


def sql_query_reader(file):
    query = open(file, "r")
    query = query.read()
    sql_file = dwh_snowflake.execute(query)

    return sql_file


def main():

    # clean data
    pd.set_option("display.max_columns", 30)

    raw_df = parse_files()

    rename_dict = {
        "Comp Set": "compset_id",
        "City": "city",
        "Property Name": "hotel_name",
        "Property ID": "hotel_id",
    }
    raw_df = raw_df.rename(columns=rename_dict)

    markets_dataframe = pd.DataFrame(
        sql_query_reader(MARKETS_DATA), columns=["city", "market", "state", "country"]
    )

    merged_df = pd.merge(left=raw_df, right=markets_dataframe, on=["city"], how="left")

    # pivot columns into rows
    merged_df = pd.melt(
        merged_df,
        id_vars=[
            "compset_id",
            "hotel_id",
            "hotel_name",
            "Brand",
            "Parent Company",
            "Rooms",
            "Data From",
            "Data To",
            "Chain Scale",
            "Market Name",
            "Address",
            "Zip Code",
            "city",
            "Latitude",
            "Longitude",
            "market",
            "state",
            "country",
        ],
        var_name="response_month",
    )

    merged_df = merged_df[FINAL_COLUMNS]

    merged_df["response_month"] = pd.to_datetime(
        merged_df["response_month"], format="%Y-%m-%d", errors="coerce"
    )

    # create table in Snowflake
    json_schema = json.loads(read_file(SCHEMA_PATH))  # converts to a dict
    dwh_snowflake.create_table(json_schema, env="")

    existing_data = pd.DataFrame(sql_query_reader(EXISTING_DATA_QUERY), columns=FINAL_COLUMNS)

    existing_data["response_month"] = pd.to_datetime(
        existing_data["response_month"], format="%Y-%m-%d", errors="coerce"
    )

    dedupe_columns = ["hotel_id", "hotel_name", "response_month"]

    # prevents duplicate rows from being ingested each quarter since new .xlsx files can repeat data
    final_data_to_load = pd.concat([existing_data, merged_df]).drop_duplicates(
        subset=dedupe_columns, keep="first"
    )

    dwh_snowflake.truncate_table(json_schema)

    csv_buffer = StringIO()
    final_data_to_load.to_csv(csv_buffer, sep=",", index=False)
    S3_resource.Object(BUCKET, S3_KEY2).put(Body=csv_buffer.getvalue())

    # Using aws_hook just to export aws creds as env variables.
    dwh_snowflake.load_csv_from_s3(
        json_schema,
        BUCKET,
        S3_KEY2,
        aws_key_id=AWS_CREDS[0],
        aws_secret_key=AWS_CREDS[1],
        aws_session_token=AWS_CREDS[2],
        compression="NONE",
    )


if __name__ == "__main__":
    main()
