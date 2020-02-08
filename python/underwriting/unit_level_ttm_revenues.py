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
SEASONALITY_INDEXES_DATA = os.path.join(os.path.dirname(__file__), 'seasonality_indexes.sql')
EXISTING_DATA_QUERY = os.path.join(os.path.dirname(__file__),'existing_data.sql')
SCHEMA_PATH = os.path.join(os.path.dirname(__file__),'unit_level_monthly_revenues.json')  #table schema
AWS_CREDS = AwsHook().get_credentials(region_name='us-east-1')

def sql_query_reader(file):
    query = open(file, 'r')
    query = query.read()
    sql_file = dwh_snowflake.execute(query)

    return sql_file

def read_file(file_name):
    file = open(file_name, 'r')
    file = file.read()

    return file


def tabulate_unit_ttm_revpars(df):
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
            'bookable_days': 'sum',
            'deseasonalized_str_revenue_usd': 'sum',
            'deseasonalized_str_revenue_native': 'sum',
            'deramped_str_revenue_usd': 'sum',
            'deramped_str_revenue_usd': 'sum',
            'fully_adjusted_str_revenue_usd': 'sum',
            'fully_adjusted_str_revenue_native': 'sum',
            'official_bookable_days': 'sum',
            'official_revpar_usd': 'mean',  # average monthly revpar. to be used if bookable_days_ttm < 300
            'official_revpar_native': 'mean'
            }).reset_index().drop('level_1', axis=1)
    )
    
    # rename to avoid conflict with the non-rolling value
    df_units_mo_rolling = df_units_mo_rolling.rename({'official_revpar_usd': 'average_monthly_revpar_usd'}, axis=1)
    df_units_mo_rolling = df_units_mo_rolling.rename({'official_revpar_native': 'average_monthly_revpar_native'}, axis=1)
    
    df = df.join(df_units_mo_rolling, rsuffix='_ttm').drop('unit_id_ttm', axis=1)

    return df
    #df = _compute_revpars(df, suffix='_ttm')

    # Note: what follows is complicated because of how we define TTM revPAR:
    # if bookable_days_ttm >= 300: sum(unadjusted_revenue) / sum(bookable_days)
    #   Note: even if a month has < 7 bookable_days, these days are counted
    # elif bookable_days_ttm < 300: take the average revPAR for months with >= 7 bookable_days
    # From this, you see that the bookable_days accounting is different (in addition to revpar)
    # Perhaps this logic can be simplified.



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

    #df1 = tabulate_unit_ttm_revpars(base_dataframe)

    print(base_dataframe.head(20))

    for i in base_dataframe.columns:
        print(i)



if __name__ == "__main__":
    main()