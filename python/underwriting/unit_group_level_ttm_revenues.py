import boto3
import datetime
import dateutil.relativedelta as relativedelta
import json
import numpy as np
import os
import pandas as pd
import pytz
from dengbase.aws.aws_hook import AwsHook
from dengbase.sonder_snowflake import SonderSnowflake
from io import StringIO

from python.snowflake_default_config import get_snowflake_default_config

snowflake_default_config = get_snowflake_default_config()

dwh_snowflake = SonderSnowflake(
    database="dwh",
    schema="ia_forecasting",
    user=os.getenv("SNOWFLAKE_USER"),
    password=os.getenv("SNOWFLAKE_PASSWORD"),
    role=snowflake_default_config.role,
    account=snowflake_default_config.account,
    warehouse=snowflake_default_config.warehouse,
)

S3 = boto3.resource("s3")
BASE_DATA = os.path.join(os.path.dirname(__file__), "unit_level_ttm_revenues_base_query.sql")
EXISTING_DATA_QUERY = os.path.join(
    os.path.dirname(__file__), "existing_unit_group_revenue_data.sql"
)
SCHEMA_PATH = os.path.join(
    os.path.dirname(__file__), "unit_group_level_ttm_revenues.json"
)  # table schema
AWS_CREDS = AwsHook().get_credentials(region_name="us-east-1")
S3_KEY = "investment_analyst_database/unit-revenues/unit_group_level_ttm_revenues.csv"
BUCKET_NAME = "underwriting-data"


def sql_query_reader(file):
    query = open(file, "r")
    query = query.read()
    sql_file = dwh_snowflake.execute(query)

    return sql_file


def read_file(file_name):
    file = open(file_name, "r")
    file = file.read()

    return file


def tabulate_unit_group_ttm_values(df):
    """
    Compute TTM revpars on a unit level. See comments in the function for explanation.
    Args:
            df (pd.DataFrame): Sonder monthly unit economics data
    Returns:
            pd.DataFrame: Sonder TTM unit economics data with revPARs added
    """
    # this is hacky: dropping `bookable_days_ttm` bc its removal here makes
    # for easier naming where it gets regenerated below
    # df = df.drop('bookable_days_ttm', axis=1)

    # sort to facilitate windows partitioned over past 12 rows (months) for unit
    df = df.sort_values(["building_bed_sleep_id", "month_date"]).reset_index(drop=True)

    # rolling 12 mo calculation
    df_units_mo_rolling = (
        df.groupby("building_bed_sleep_id")
        .rolling(window=12, min_periods=1)
        .agg(
            {
                "unadjusted_str_revenue_usd": "sum",
                "unadjusted_str_revenue_native": "sum",
                "booked_days": "sum",
                "bookable_days": "sum",
                "official_bookable_days": "sum",
                "unadjusted_str_revenue_usd": "sum",
                "unadjusted_str_revenue_native": "sum",
                "deseasonalized_str_revenue_usd": "sum",
                "deseasonalized_str_revenue_native": "sum",
                "deramped_str_revenue_usd": "sum",
                "deramped_str_revenue_native": "sum",
                "official_str_revenue_usd": "sum",
                "official_str_revenue_native": "sum",
                "fully_adjusted_str_revenue_usd": "sum",
                "fully_adjusted_str_revenue_native": "sum",
            }
        )
        .reset_index()
        .drop("level_1", axis=1)
    )

    # rename to avoid conflict with the non-rolling value

    df = df.join(df_units_mo_rolling, rsuffix="_ttm").drop("building_bed_sleep_id_ttm", axis=1)

    return df


def calculate_ttm_revpars(df):

    df["unadjusted_revpar_usd_ttm"] = df["unadjusted_str_revenue_usd_ttm"] / df["bookable_days_ttm"]
    df["unadjusted_revpar_native_ttm"] = (
        df["unadjusted_str_revenue_native_ttm"] / df["bookable_days_ttm"]
    )

    df["deseasonalized_revpar_usd_ttm"] = (
        df["deseasonalized_str_revenue_usd_ttm"] / df["bookable_days_ttm"]
    )
    df["deseasonalized_revpar_native_ttm"] = (
        df["deseasonalized_str_revenue_native_ttm"] / df["bookable_days_ttm"]
    )

    df["deramped_revpar_usd_ttm"] = df["deramped_str_revenue_usd_ttm"] / df["bookable_days_ttm"]
    df["deramped_revpar_native_ttm"] = (
        df["deramped_str_revenue_native_ttm"] / df["bookable_days_ttm"]
    )

    df["fully_adjusted_revpar_usd_ttm"] = (
        df["fully_adjusted_str_revenue_usd_ttm"] / df["bookable_days_ttm"]
    )
    df["fully_adjusted_revpar_native_ttm"] = (
        df["fully_adjusted_str_revenue_native_ttm"] / df["bookable_days_ttm"]
    )

    df["average_monthly_revpar_usd_ttm"] = (
        df["official_str_revenue_usd_ttm"] / df["official_bookable_days_ttm"]
    )
    df["average_monthly_revpar_native_ttm"] = (
        df["official_str_revenue_native_ttm"] / df["official_bookable_days_ttm"]
    )

    return df


def calc_ttm_occupancy_rate(df):

    df["occupancy_rate_ttm"] = df["booked_days_ttm"] / df["bookable_days_ttm"]

    return df


def main():

    pd.set_option("use_inf_as_na", True)
    pd.set_option("display.max_columns", 60)

    base_dataframe = pd.DataFrame(
        sql_query_reader(BASE_DATA),
        columns=[
            "unit_id",
            "month_date",
            "building_bed_sleep_id",
            "city",
            "br_count",
            "sleeps",
            "availability_start_date",
            "approx_dead_date",
            "currency",
            "booked_days",
            "bookable_days",
            "occupancy_rate",
            "is_live",
            "ramp_month",
            "ramp_index",
            "month",
            "seasonality_index",
            "unadjusted_str_revenue_usd",
            "unadjusted_str_revenue_native",
            "deseasonalized_str_revenue_usd",
            "deseasonalized_str_revenue_native",
            "deramped_str_revenue_usd",
            "deramped_str_revenue_native",
            "fully_adjusted_str_revenue_usd",
            "fully_adjusted_str_revenue_native",
            "bookable_days_ttm",
            "official_bookable_days",
            "official_str_revenue_usd",
            "official_str_revenue_native",
            "unadjusted_revpar_usd",
            "unadjusted_revpar_native",
            "deseasonalized_revpar_usd",
            "deseasonalized_revpar_native",
            "deramped_revpar_usd",
            "deramped_revpar_native",
            "fully_adjusted_revpar_usd",
            "fully_adjusted_revpar_native",
            "official_revpar_usd",
            "official_revpar_native",
        ],
    )

    del base_dataframe["bookable_days_ttm"]

    df = tabulate_unit_group_ttm_values(base_dataframe)
    df = calculate_ttm_revpars(df)
    df = calc_ttm_occupancy_rate(df)

    del df["unit_id"]
    del df["booked_days"]
    del df["bookable_days"]
    del df["occupancy_rate"]
    del df["is_live"]
    del df["month"]
    del df["ramp_month"]
    del df["ramp_index"]
    del df["approx_dead_date"]
    del df["availability_start_date"]
    del df["seasonality_index"]
    del df["official_bookable_days"]
    del df["official_str_revenue_usd"]
    del df["official_str_revenue_native"]
    del df["unadjusted_revpar_usd"]
    del df["unadjusted_revpar_native"]
    del df["deseasonalized_revpar_usd"]
    del df["deseasonalized_revpar_native"]
    del df["deramped_revpar_usd"]
    del df["deramped_revpar_native"]
    del df["fully_adjusted_revpar_usd"]
    del df["fully_adjusted_revpar_native"]
    del df["official_revpar_usd"]
    del df["official_revpar_native"]
    del df["unadjusted_str_revenue_usd"]
    del df["unadjusted_str_revenue_native"]
    del df["deseasonalized_str_revenue_usd"]
    del df["deseasonalized_str_revenue_native"]
    del df["deramped_str_revenue_usd"]
    del df["deramped_str_revenue_native"]
    del df["fully_adjusted_str_revenue_usd"]
    del df["fully_adjusted_str_revenue_native"]

    values = {
        "occupancy_rate_ttm": 0,
        "bookable_days_ttm": 0,
        "unadjusted_str_revenue_usd_ttm": 0,
        "unadjusted_str_revenue_native_ttm": 0,
        "booked_days_ttm": 0,
        "deseasonalized_str_revenue_usd_ttm": 0,
        "deseasonalized_str_revenue_native_ttm": 0,
        "deramped_str_revenue_usd_ttm": 0,
        "deramped_str_revenue_native_ttm": 0,
        "deramped_revpar_usd_ttm": 0,
        "deramped_revpar_native_ttm": 0,
        "official_str_revenue_usd_ttm": 0,
        "official_str_revenue_native_ttm": 0,
        "average_monthly_revpar_usd_ttm": 0,
        "average_monthly_revpar_native_ttm": 0,
        "fully_adjusted_str_revenue_usd_ttm": 0,
        "fully_adjusted_str_revenue_native_ttm": 0,
        "fully_adjusted_revpar_usd_ttm": 0,
        "fully_adjusted_revpar_native_ttm": 0,
        "unadjusted_revpar_usd_ttm": 0,
        "unadjusted_revpar_native_ttm": 0,
        "deseasonalized_revpar_usd_ttm": 0,
        "deseasonalized_revpar_native_ttm": 0,
        "official_bookable_days_ttm": 0,
    }

    df = df.fillna(value=values)

    df = df[
        [
            "building_bed_sleep_id",
            "month_date",
            "city",
            "br_count",
            "sleeps",
            "currency",
            "booked_days_ttm",
            "bookable_days_ttm",
            "official_bookable_days_ttm",
            "occupancy_rate_ttm",
            "unadjusted_str_revenue_usd_ttm",
            "unadjusted_str_revenue_native_ttm",
            "unadjusted_revpar_usd_ttm",
            "unadjusted_revpar_native_ttm",
            "deseasonalized_str_revenue_usd_ttm",
            "deseasonalized_str_revenue_native_ttm",
            "deseasonalized_revpar_usd_ttm",
            "deseasonalized_revpar_native_ttm",
            "deramped_str_revenue_usd_ttm",
            "deramped_str_revenue_native_ttm",
            "deramped_revpar_usd_ttm",
            "deramped_revpar_native_ttm",
            "official_str_revenue_usd_ttm",
            "official_str_revenue_native_ttm",
            "average_monthly_revpar_usd_ttm",
            "average_monthly_revpar_native_ttm",
            "fully_adjusted_str_revenue_usd_ttm",
            "fully_adjusted_str_revenue_native_ttm",
            "fully_adjusted_revpar_usd_ttm",
            "fully_adjusted_revpar_native_ttm",
        ]
    ]

    json_schema = json.loads(read_file(SCHEMA_PATH))  # converts to a dict
    dwh_snowflake.create_table(json_schema, env="")  # creates table in Snowflake

    existing_data = pd.DataFrame(
        sql_query_reader(EXISTING_DATA_QUERY),
        columns=[
            "building_bed_sleep_id",
            "month_date",
            "city",
            "br_count",
            "sleeps",
            "currency",
            "booked_days_ttm",
            "bookable_days_ttm",
            "official_bookable_days_ttm",
            "occupancy_rate_ttm",
            "unadjusted_str_revenue_usd_ttm",
            "unadjusted_str_revenue_native_ttm",
            "unadjusted_revpar_usd_ttm",
            "unadjusted_revpar_native_ttm",
            "deseasonalized_str_revenue_usd_ttm",
            "deseasonalized_str_revenue_native_ttm",
            "deseasonalized_revpar_usd_ttm",
            "deseasonalized_revpar_native_ttm",
            "deramped_str_revenue_usd_ttm",
            "deramped_str_revenue_native_ttm",
            "deramped_revpar_usd_ttm",
            "deramped_revpar_native_ttm",
            "official_str_revenue_usd_ttm",
            "official_str_revenue_native_ttm",
            "average_monthly_revpar_usd_ttm",
            "average_monthly_revpar_native_ttm",
            "fully_adjusted_str_revenue_usd_ttm",
            "fully_adjusted_str_revenue_native_ttm",
            "fully_adjusted_revpar_usd_ttm",
            "fully_adjusted_revpar_native_ttm",
        ],
    )

    dedupe_columns = ["building_bed_sleep_id", "month_date"]

    df["month_date"] = pd.to_datetime(df["month_date"], format="%Y-%m-%d", errors="coerce")

    existing_data["month_date"] = pd.to_datetime(
        existing_data["month_date"], format="%Y-%m-%d", errors="coerce"
    )

    final_data_to_load = pd.concat([existing_data, df]).drop_duplicates(
        subset=dedupe_columns, keep="last"
    )

    dwh_snowflake.truncate_table(json_schema)

    csv_buffer = StringIO()
    final_data_to_load.to_csv(csv_buffer, sep=",", index=False)
    S3.Object(BUCKET_NAME, S3_KEY).put(Body=csv_buffer.getvalue())

    # Using aws_hook just to export aws creds as env variables.
    dwh_snowflake.load_csv_from_s3(
        json_schema,
        BUCKET_NAME,
        S3_KEY,
        aws_key_id=AWS_CREDS[0],
        aws_secret_key=AWS_CREDS[1],
        aws_session_token=AWS_CREDS[2],
        compression="NONE",
    )


if __name__ == "__main__":
    main()
