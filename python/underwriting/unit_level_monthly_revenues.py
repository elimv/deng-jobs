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
    warehouse=snowflake_default_config.warehouse,
    account=snowflake_default_config.account,
)

S3 = boto3.resource("s3")
MUE_DATA = os.path.join(os.path.dirname(__file__), "sonder_units_monthly.sql")
SEASONALITY_INDEXES_DATA = os.path.join(os.path.dirname(__file__), "seasonality_indexes.sql")
EXISTING_DATA_QUERY = os.path.join(os.path.dirname(__file__), "existing_data.sql")
SCHEMA_PATH = os.path.join(
    os.path.dirname(__file__), "unit_level_monthly_revenues.json"
)  # table schema
AWS_CREDS = AwsHook().get_credentials(region_name="us-east-1")
BUCKET_NAME = "underwriting-data"
S3_KEY = "investment_analyst_database/unit-revenues/unit_level_monthly_revenues.csv"


def sql_query_reader(file):
    query = open(file, "r")
    query = query.read()
    sql_file = dwh_snowflake.execute(query)

    return sql_file


def read_file(file_name):
    file = open(file_name, "r")
    file = file.read()

    return file


def load_sonder_mue_data():
    """
    Load `monthly_unit_economics` data. Datetime handling
    Args:
            sfdb (object): SonderSnowflake connection object
    Returns:
            pandas.DataFrame: monthly unit economics data
    """
    df = pd.DataFrame(
        sql_query_reader(MUE_DATA),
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
            "str_monthly_revenue_usd",
            "str_monthly_revenue_native",
        ],
    )

    # Handle datetimes
    df["availability_start_date"] = pd.to_datetime(df["availability_start_date"], format="%Y-%m-%d")
    df["month_date"] = pd.to_datetime(df["month_date"], format="%Y-%m-%d")

    # coercing because 3000-01-01 is out of range
    df["approx_dead_date"] = pd.to_datetime(
        df["approx_dead_date"], format="%Y-%m-%d", errors="coerce"
    )

    """Note: approx_dead_date is pulled from a truncate and load table
	that does not maintain a history of unit level changes. As of Feb 2020,
	there are a total of 92 units that apppear to have shifted from a "dead"
	status back to some form of live status for all time. Thus, there is a potential
	for "dead" units to disappear entirely from this analysis depending on when the
	script is run, or for a unit to have an approx_dead_date, change to live,
	and then receive a new approx_dead_date later on."""

    # setting NaT to 2099-12-31 to facilitate equality comparisons
    df.loc[df["approx_dead_date"].isnull(), "approx_dead_date"] = datetime.date(2099, 12, 31)

    return df


def fill_month_dates(df):
    """
    Tech debt: Make this easier to digest.

    Padding units month-dates, so there's a history after a unit goes dead
    for its TTM numbers to be filled into.
    Args:
            df (pd.DataFrame): Sonder monthly unit economics data
    Returns:
            pandas.DataFrame: monthly unit economics data with dates filled in
    """
    # This provides a list of dates to provisionally populate for all units
    df_dates = df[["month_date"]].drop_duplicates()
    df_dates["key"] = 1

    measure_cols = [
        "booked_days",
        "bookable_days",
        "str_monthly_revenue_usd",
        "str_monthly_revenue_native",
    ]
    constant_cols = list(set(df.columns) - set(measure_cols + ["month_date"]))

    # cross join the constant columns for our monthly unit economics dataframe with
    # the list of all dates
    df_tmp = df[constant_cols].drop_duplicates()
    df_tmp["key"] = 1
    df_tmp = df_tmp.merge(df_dates, on="key")
    df_tmp = df_tmp.drop("key", axis=1)

    # merge constant columns/all dates with the monthly unit economics df
    on_cols = constant_cols + ["month_date"]
    df = df_tmp.merge(df, on=on_cols, how="left")
    # filling NAs so dates after the approx dead date have 0 for, e.g., TTM revenue
    df[measure_cols] = df[measure_cols].fillna(0)

    # remove dates 12 months after dead date - this is when a dead unit no longer
    # contributes to its unit group's TTM values
    df["max_date"] = df["approx_dead_date"] + datetime.timedelta(days=365)
    df = df.loc[df["month_date"] <= df["max_date"]]

    return df


def remove_pre_bookable_data(df):
    """
    There are entries in MUE for months before a unit's `mue.availability_start_date` date.
    This removes those entries from entering into our pipeline. Revenue does not
    appear to be logged before `availability_start_date`, which supports this clean-up.
    Args:
            df (pd.DataFrame): Sonder monthly unit economics data
    Returns:
            pandas.DataFrame: monthly unit economics data with months prior to
            availability start removed
    """
    # Round `availability_start_date` down to the first day of its month
    series_floored_availability_start_date = (
        pd.to_datetime(df["availability_start_date"]).dt.to_period("M").dt.to_timestamp()
    )

    df = df.loc[series_floored_availability_start_date <= df["month_date"]]

    return df


def clean_sonder_data(df):
    """
    Removing entries associated with datetimes we want to exclude.
    Args:
            df (pd.DataFrame): Sonder monthly unit economics data
    Returns:
            pandas.DataFrame: monthly unit economics data extraneous dates removed
    """
    # df = fill_month_dates(df)
    # df = remove_pre_bookable_data(df)
    df["month"] = df[
        "month_date"
    ].dt.month  # http://pandas.pydata.org/pandas-docs/stable/user_guide/indexing.html#returning-a-view-versus-a-copy

    # sort to facilitate subsequent windowing
    df = df.sort_values(["unit_id", "month_date"])

    return df


def assemble_ramp_indexes(df):
    """
    Assignment of ramp indices to Sonder units for adjustments in revenue calculations.
    Ramp indices commence on the `month_date` corresponding to `availability_start_date`,
    but skip months with no STR.
    Args:
            df (pd.DataFrame): Sonder monthly unit economics data
    Returns:
            pd.DataFrame: Sonder monthly unit economics data with ramp indices properly assigned
    """

    df_ramp_indexes = pd.DataFrame(
        [
            (0, 0.720),
            (1, 0.870),
            (2, 0.920),
            (3, 0.945),
            (4, 0.960),
            (5, 0.970),
            (6, 0.977),
            (7, 0.983),
            (8, 0.987),
            (9, 0.990),
            (10, 0.993),
            (11, 0.995),
            (12, 0.997),
            (13, 0.999),
            (14, 1.000),
        ],
        columns=["ramp_month", "ramp_index"],
    )

    def is_live(str_monthly_revenue_native):
        """
        We define a unit as live in revenue computations during its ramping months
        only if it has STR in that month.
        There is no other special treatment of months lacking STR, although months
        with bookable_days < 7 get omitted from TTM computations if
        bookable_days_ttm < 300. This seems arbitrary, but enforces precedent.
        Args:
                str_monthly_revenue_native (int): STR revenue
        Returns:
                bool: whether STR is zero
        """
        if (
            str_monthly_revenue_native == 0
        ):  # no need to include usd since usd will also be 0 if native is 0
            return 0
        return 1

    # Note here we flag if months have revenue for setting ramp indices
    df["is_live"] = df["str_monthly_revenue_native"].apply(lambda x: is_live(x))

    df["ramp_month"] = (
        df.loc[df["is_live"] == 1].groupby("unit_id")["month_date"].rank()
        - 1  # ramp indices are 0-based; rank is 1-based
    )

    # only assign ramp indices if ramping and if live
    df.loc[df["ramp_month"] > 14, "ramp_month"] = np.nan
    df = df.merge(df_ramp_indexes, on="ramp_month", how="left")
    df.loc[df["ramp_index"].isnull(), "ramp_index"] = 1.0

    return df


def assemble_seasonality_indexes(df):
    """
    Fetch seasonality indices from DB. Assumes that they are defined on a
    month basis and only one index exists for a given month. This may change if
    we decide to recompute them.
    Args:
            sfdb (object): SonderSnowflake connection object
            df (pd.DataFrame): Sonder monthly unit economics data
    Returns:
            pd.DataFrame: Sonder monthly unit economics data with seasonality indices
            properly assigned
    """

    df_seasonality_indexes = pd.DataFrame(
        sql_query_reader(SEASONALITY_INDEXES_DATA),
        columns=["city", "br_count", "month", "seasonality_index"],
    )

    df = df.merge(df_seasonality_indexes, on=["month", "city", "br_count"])

    return df


def compute_monthly_revenues(df):
    """
    Tabulating all possible adjustments to STR.

    Note that the choice of which correction our "published" or "official" value
    for TTM takes on is deferred to later steps. We apply the correction to the
    revenue numbers rather than to the revPAR for convenience.
    Args:
            df (pd.DataFrame): Sonder monthly unit economics data
    Returns:
            pd.DataFrame: Sonder monthly unit economics data with new columns holding
            revenue adjustments
    """

    df = df.rename({"str_monthly_revenue_native": "unadjusted_str_revenue_native"}, axis=1)
    df = df.rename({"str_monthly_revenue_usd": "unadjusted_str_revenue_usd"}, axis=1)

    df["deseasonalized_str_revenue_usd"] = (
        df["unadjusted_str_revenue_usd"] / df["seasonality_index"]
    )
    df["deseasonalized_str_revenue_native"] = (
        df["unadjusted_str_revenue_native"] / df["seasonality_index"]
    )

    df["deramped_str_revenue_usd"] = df["unadjusted_str_revenue_usd"] / df["ramp_index"]
    df["deramped_str_revenue_native"] = df["unadjusted_str_revenue_native"] / df["ramp_index"]

    df["fully_adjusted_str_revenue_usd"] = df["deseasonalized_str_revenue_usd"] / df["ramp_index"]
    df["fully_adjusted_str_revenue_native"] = (
        df["deseasonalized_str_revenue_native"] / df["ramp_index"]
    )

    return df


def tabulate_unit_ttm_bookable_days(df):
    """For the purpose of determining `official_str`, we need ttm_bookable_days
    in our monthly revenue dataframe. This will be used to define what the STR
    should be (whether to incorporate deramping, deseasonalizing & average over
    months in the revPAR calculation).
    Args:
            df (pd.DataFrame): Sonder monthly unit economics data
    Returns:
            pd.DataFrame: Sonder monthly unit economics data with new column holding
            TTM bookable days
    """

    # sort to facilitate windows partitioned over past 12 mo for unit
    df = df.sort_values(["unit_id", "month_date"]).reset_index(drop=True)

    df_units_mo_rolling = (
        df.groupby("unit_id")
        .rolling(window=12, min_periods=1)
        .agg(
            {
                "bookable_days": "sum",
            }
        )
        .reset_index()
        .drop("level_1", axis=1)
    )

    # adds bookable_days_ttm. dropping other joined columns as they're irrelevant
    df = df.join(df_units_mo_rolling, rsuffix="_ttm").drop(["unit_id_ttm"], axis=1)

    return df


def tabulate_official_str(df, currency):
    """
    Applies the business rule around which STR to use in measures
    according to the comment at the top of this script.
    Q: If STR == 0 but these conditions are met, should we include even if
    bookable_days_ttm >= 300?
    Args:
            df (pd.DataFrame): Sonder monthly unit economics data
    Returns:
            pd.DataFrame: Sonder monthly unit economics data with new column holding
            official STR for use in revPAR calculations
    """

    def rule_based_str(x):
        """
        Confers whether to use adjusted (deseasonalized and deramped) or
        unadjusted revenue.
        Args:
                x (pd.DataFrame row): row of Sonder monthly unit economics data
        Returns:
                float: official STR value
        """

        if x["bookable_days_ttm"] >= 300:
            return x[f"unadjusted_str_revenue_{currency}"]
        elif x["bookable_days"] > 7:
            return x[f"fully_adjusted_str_revenue_{currency}"]

        return None

    df[f"official_str_revenue_{currency}"] = df.apply(lambda x: rule_based_str(x), axis=1)

    return df


def tabulate_official_bookable_days(df):
    """
    Applies the business rule around how the value for monthly bookable_days (which
    roll up to the denominator in revPAR calculations) is chosen.
    Args:
            df (pd.DataFrame): Sonder monthly unit economics data
    Returns:
            pd.DataFrame: Sonder monthly unit economics data with new column holding
            official bookable days for use in revPAR calculations
    """

    def rule_based_bookable_days(x):
        """
        Confers whether to use a month in TTM calculations. Set to NULL
        and enforce exclusion of that month if below conditions are not met.
        Args:
                x (pd.DataFrame row): row of Sonder monthly unit economics data
        Returns:
                float: official bookable days value
        """

        if (x["bookable_days_ttm"] >= 300) | (x["bookable_days"] > 7):
            return x["bookable_days"]

        return None

    df["official_bookable_days"] = df.apply(lambda x: rule_based_bookable_days(x), axis=1)
    df["occupancy_rate"] = df["booked_days"] / df["bookable_days"]

    return df


def compute_revpars(df, suffix=""):
    """
    Suffix allows for passing in `_ttm`. By default, no suffix is applied
    which is consistent with computing monthly numbers. Note these are not necessarily
    the revPARs that are published due to business rule constraints.
    Args:
            df (pd.DataFrame): Sonder economics data
            suffix (str): column suffix. set to '_ttm' as needed
    Returns:
            pd.DataFrame: Sonder economics data with new columns holding
            revPAR computed in different manners
    """

    df[f"unadjusted_revpar_usd"] = df[f"unadjusted_str_revenue_usd"] / df[f"bookable_days"]
    df[f"unadjusted_revpar_native"] = df[f"unadjusted_str_revenue_native"] / df[f"bookable_days"]

    df[f"deseasonalized_revpar_usd"] = df[f"deseasonalized_str_revenue_usd"] / df[f"bookable_days"]
    df[f"deseasonalized_revpar_native"] = (
        df[f"deseasonalized_str_revenue_native"] / df[f"bookable_days"]
    )

    df[f"deramped_revpar_usd"] = df[f"deramped_str_revenue_usd"] / df[f"bookable_days"]
    df[f"deramped_revpar_native"] = df[f"deramped_str_revenue_native"] / df[f"bookable_days"]

    df[f"fully_adjusted_revpar_usd"] = df[f"fully_adjusted_str_revenue_usd"] / df[f"bookable_days"]
    df[f"fully_adjusted_revpar_native"] = (
        df[f"fully_adjusted_str_revenue_native"] / df[f"bookable_days"]
    )

    df["official_revpar_usd"] = df["official_str_revenue_usd"] / df["official_bookable_days"]
    df["official_revpar_native"] = df["official_str_revenue_native"] / df["official_bookable_days"]

    return df


"""def remove_dead_units(df): #remove dead units, but forget about TTM

	Tech debt: should be combined with above function.
	For all units, we remove entries where month_date is greater
	than approx_dead_date for publishing unit-level TTMs. The inclusion
	of month_dates greater than approx_dead_date was done so that
	unit group-level TTMs can still use the units revenue numbers. Since
	our published unit-level TTMs dont have this requirement, we delete
	the extraneous rows here.
	Args:
		df (pd.DataFrame): Sonder units TTM data
	Returns:
		pd.DataFrame: Sonder units TTM data with month_dates after approx_dead_date removed

	df = df.loc[df['month_date'] <= df['approx_dead_date']]

	return df"""


def main():

    pd.set_option("use_inf_as_na", True)
    pd.set_option("display.max_columns", 60)

    raw_df = load_sonder_mue_data()
    raw_df = fill_month_dates(raw_df)
    raw_df = remove_pre_bookable_data(raw_df)
    raw_df = clean_sonder_data(raw_df)
    raw_df = assemble_ramp_indexes(raw_df)
    raw_df = assemble_seasonality_indexes(raw_df)
    raw_df = compute_monthly_revenues(raw_df)
    raw_df = tabulate_unit_ttm_bookable_days(raw_df)
    raw_df = tabulate_official_str(raw_df, currency="usd")
    raw_df = tabulate_official_str(raw_df, currency="native")
    raw_df = tabulate_official_bookable_days(raw_df)
    final_df = compute_revpars(raw_df)

    # fill NaN values with 0

    values = {
        "official_str_revenue_usd": 0,
        "official_str_revenue_native": 0,
        "official_bookable_days": 0,
        "occupancy_rate": 0,
        "unadjusted_revpar_usd": 0,
        "unadjusted_revpar_native": 0,
        "deseasonalized_revpar_native": 0,
        "deseasonalized_revpar_usd": 0,
        "deramped_revpar_native": 0,
        "deramped_revpar_usd": 0,
        "fully_adjusted_revpar_usd": 0,
        "fully_adjusted_revpar_native": 0,
        "official_revpar_native": 0,
        "official_revpar_usd": 0,
    }
    final_df = final_df.fillna(value=values)

    del final_df["max_date"]

    final_df = final_df[
        [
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
        ]
    ]

    json_schema = json.loads(read_file(SCHEMA_PATH))  # converts to a dict
    dwh_snowflake.create_table(json_schema, env="")  # creates table in Snowflake

    existing_data = pd.DataFrame(
        sql_query_reader(EXISTING_DATA_QUERY),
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

    dedupe_columns = ["unit_id", "month_date"]

    final_df["month_date"] = pd.to_datetime(
        final_df["month_date"], format="%Y-%m-%d", errors="coerce"
    )

    existing_data["month_date"] = pd.to_datetime(
        existing_data["month_date"], format="%Y-%m-%d", errors="coerce"
    )

    final_data_to_load = pd.concat([existing_data, final_df]).drop_duplicates(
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
