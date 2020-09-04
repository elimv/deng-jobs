import os
import jinja2
import pandas as pd
import numpy as np
import datetime as dt
from dengbase.sonder_snowflake import SonderSnowflake

ALERT_NAME = "CA1"
rmp_db = str(os.getenv('RMP_DB')).lower()
prod_repl_db = str(os.getenv('PROD_REPL_DB')).lower()
todays_date_no_tz = pd.to_datetime(pd.to_datetime('now').tz_localize('UTC').tz_convert('America/Los_Angeles').strftime('%Y-%m-%d')) + pd.Timedelta(13, 'h')
todays_date_no_tz = todays_date_no_tz.strftime('%Y-%m-%d')
DWH = SonderSnowflake(user=os.environ['SNOWFLAKE_USER'],
                      password=os.environ['SNOWFLAKE_PASSWORD'],
                      warehouse='data_etl',
                      account='yq44389.us-east-1',
                      role='DWH_WRITEREAD',
                      database=rmp_db,
                      schema='rm_platform')
HISTORY_SQL = "select * from {}.rm_platform.ym_alerts where alert_type = '{}' and city ilike '{}' "


def _read_file(dir_path, file_name):
    with open("{}/{}".format(dir_path, file_name)) as f:
        output = f.read()
    return output


########################################
# FOR ALERT CA1 ####
########################################

def CA1_analyze(city):
    ''' Does the heavy lifting to analyze CA1.
    Returns a list of CA1 alerts w/ 'messy' columns.

    :param city: city object containing city info
    :param snow_eng: .engine from snowflake controller
    :rtype: pd.DataFrame
    '''
    # Some data validation
    # On second thought... I would really prefer this does not bomb out and stop running!
    # Query does 90% of the lifting
    dir_path = os.path.dirname(os.path.realpath(__file__))
    (base_dir, alerts) = os.path.split(dir_path)
    query_path = str(base_dir) + '/queries/'
    query_file = ALERT_NAME + '.sql'
    sql_to_exec = jinja2.Template(_read_file(query_path, query_file)).render(city_name=city.city_name,
                                                                             prod_repl_db=prod_repl_db,
                                                                             rmp_db=rmp_db,
                                                                             ca1_limit=city.ca1_num_alerts)
    df = DWH.query_to_df(sql_to_exec)
    df.columns = df.columns.str.lower()
    if len(df) < 1:
        print('CA1 reads no >1 pickup from this city. Possible table read error')
        return None

    df = df.replace([np.inf, -np.inf], np.nan)
    df.dropna(inplace=True)
    if len(df) < 1:
        print('Invalid data read!')
        return None

    # print(df)
    return df


def CA1_clean(df, city_obj):
    '''Cleans the messy DataFrame from CA1_Analyze. The column names must
    match exactly with the columns in the Snowflake Table or Snowflake
    controller will raise SQL errors when written.
    Returns the cleaned pd.DataFrame
    :param df: pd.DataFrame from CA1_Analyze
    :rtype: pd.DataFrame
    '''
    # print('Cleaning')
    df = df.copy()
    df.rename(columns={
        'target_date': 'date_affected',
        'total_availability_t_0': 'unit_count_segment',
        'pickup_t_1': 'ca1_t1_pickup',
        }, inplace=True)

    df['date_affected'] = pd.to_datetime(df.date_affected).apply(lambda dd: dd.strftime('%Y-%m-%d'))
    df['reported_at'] = dt.datetime.now()
    df['alert_type'] = 'CA1'
    df['alert_name'] = 'T1 Pickup Alert'
    df['city_id'] = city_obj.city_id
    df['city'] = city_obj.city_name
    df['ym_assigned'] = city_obj.ym_assigned

    df.drop([
        'total_occupancy_t_0',
        'total_occupancy_t_1',
        'total_availability_t_1',
        'unit_count',
        ], inplace=True, axis=1)

    return df


def CA1_check_duplicates(df, city_obj):
    ''' Checks for duplicate rows already in YM_ALERTS by comparing key columns
    Returns pd.DataFrame of new alerts not yet contained in YM_ALERTS
    :param df: pd.DataFrame from CA1_clean()
    :rtype: pd.DataFrame
    '''
    # print('Possible values\n', df.sort_values('building_id').head())
    history_query = HISTORY_SQL.format(rmp_db, ALERT_NAME, city_obj.city_name)
    history = DWH.query_to_df(history_query)
    history.columns = history.columns.str.lower()
    history = history.loc[:, df.columns]
    history.set_index(['building_ref_adj'], drop=False, inplace=True)

    tdf = df.copy()
    tdf = tdf.append(history)
    tdf['day_reported'] = pd.to_datetime(tdf.reported_at).apply(lambda dd: dd.strftime('%Y-%m-%d'))
    tdf['target_date'] = pd.to_datetime(tdf.date_affected).apply(lambda dd: dd.strftime('%Y-%m-%d'))
    tdf = tdf.drop_duplicates(keep=False, subset=['target_date', 'building_id', 'br_count', 'day_reported'])
    df = df.loc[df.index.isin(tdf.index), :]
    if len(df) > 0:
        print('New values\n', df.sort_values('building_id').head())
    else:
        print('No new CA1 alerts')
    return df


def CA1_write(df, city_obj):
    ''' Simple wrapper to write to Snowflake (should add S3 upload)
    :param df: 'cleaned' pd.DataFrame
    '''
    table_schema = {
        'database': rmp_db,
        'schema': 'rm_platform',
        'tablename': 'ym_alerts'
    }
    DWH.insert_from_df(df=df, schema=table_schema, if_exists='append')


def CA1_package(city_obj):
    ''' Wraps the relevant alert functions together
    :param city_obj: the city_obj data
    '''
    new_alerts = CA1_analyze(city=city_obj)
    if new_alerts is None: return None
    clean_alerts = CA1_clean(df=new_alerts, city_obj=city_obj)
    fresh_alerts = CA1_check_duplicates(df=clean_alerts, city_obj=city_obj)
    if fresh_alerts is None: return None
    CA1_write(df=fresh_alerts, city_obj=city_obj)
