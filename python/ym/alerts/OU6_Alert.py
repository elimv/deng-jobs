import os
import jinja2
import pandas as pd
import numpy as np
import datetime as dt
from dengbase.sonder_snowflake import SonderSnowflake

ALERT_NAME = "OU6"
rmp_db = str(os.getenv('RMP_DB')).lower()
prod_repl_db = str(os.getenv('PROD_REPL_DB')).lower()
dwh_db = str(os.getenv('DWH_DB')).lower()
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
# FOR ALERT OU6 ####
########################################
def clean_date(ddt):
  return pd.to_datetime( ddt ).strftime('%Y-%m-%d')


def OU6_analyze(city):
    ''' Does the heavy lifting to analyze OU6.
    Overpriced/Underpriced vs hotel data.
    Measures unbooked ADR ratio between Sonder and Hotels
    and Sonder OR vs booking curve.
    Flags dates with severe mismatches.
    Returns a list of OU6 alerts w/ 'messy' columns.

    :param city: city object containing city info
    :param snow_eng: .engine from snowflake controller
    :rtype: pd.DataFrame
    '''
    # Some data validation
    # On second thought... I would really prefer this does not bomb out and stop running!
    dir_path = os.path.dirname(os.path.realpath(__file__))
    (base_dir, alerts) = os.path.split(dir_path)
    query_path = str(base_dir) + '/queries/'
    query_file = ALERT_NAME + '.sql'
    sql_to_exec = jinja2.Template(_read_file(query_path, query_file)).render(city_name=city.city_name,
                                                                             max_comps_dist=city.max_comps_dist,
                                                                             max_starrating=4,
                                                                             prod_repl_db=prod_repl_db,
                                                                             dwh_db=dwh_db,
                                                                             rmp_db=rmp_db)
    df = DWH.query_to_df(sql_to_exec)
    df.columns = df.columns.str.lower()
    df['target_date'] = df.target_date.apply(clean_date)
    # print('Segment\n', df)

    if len(df) < 1:
        print('OU6 query is empty')
        return None
    # print('The main sql output looks like\n', df.head(3))

    # Finds BOOKING CURVE
    ou5_bc_file = 'OU5_BC.sql'
    ou5_bc_sql_to_exec = jinja2.Template(_read_file(query_path, ou5_bc_file)).render(city_name=city.city_name,
                                                                                     dba_cutoff=0,
                                                                                     rmp_db=rmp_db)
    bc_df = DWH.query_to_df(ou5_bc_sql_to_exec)
    bc_df.columns = bc_df.columns.str.lower()
    bc_df['target_date'] = bc_df.target_date.apply(clean_date)
    if len(bc_df) < 1:
        print('Unable to read booking curve for OU6, skipping', city.city_name)
        return None
    # print('BC read\n', bc_df.head(3))

    df = df.merge(bc_df, on=['target_date', 'br_count'])
    # print('post mergeum\n', df.head(15))

    df = df[df.sonder_or < 1.0]

    high_dba = (df.dba > 120)
    low_dba = (~high_dba)

    # 4 Compute over-under and thresholds
    above_BC = (df.sonder_or - df.bc_target >= 0.05)
    below_BC = (df.sonder_or - df.bc_target <= -0.05)

    high_low = (df.price_ratio > 1.0) & below_BC
    low_high = (df.price_ratio < 1.0) & above_BC

    df['severity'] = df.price_ratio.copy().apply(lambda x: max(x, 1 / x))

    high_dba_flags = high_dba & (df.severity > city.ou6_high_dba_severity)
    low_dba_flags = low_dba & (df.severity > city.ou6_low_dba_severity) & (high_low | low_high)

    OU6_Alert_df = df[high_dba_flags | low_dba_flags].copy()
    # print(len(OU6_Alert_df), 'flagged dates, head\n', OU6_Alert_df.head(10))
    print('low dba count', np.sum(low_dba_flags))
    print('high dba count', np.sum(high_dba_flags))

    # If price ratio is low, suggest raising prices
    def ou6_suggestion(price_ratio, high_dba, low_dba):
        if price_ratio > 4: return 'Severe mismatch; Lower prices'
        if price_ratio < 0.25: return 'Severe mismatch; Raise prices'
        if high_dba & (price_ratio > 1): return 'Lower price to match hotel'
        if high_dba & (price_ratio < 1): return 'Raise price to match hotel'
        if low_dba & (price_ratio > 1): return 'Lower price to match hotel'
        if low_dba & (price_ratio < 1): return 'Raise price to match hotel'

    for i, idx in enumerate(OU6_Alert_df.index):
        OU6_Alert_df.loc[idx, 'suggestion'] = \
            ou6_suggestion(OU6_Alert_df.loc[idx, 'price_ratio'], high_dba[i], low_dba[i])

    if len(OU6_Alert_df) > 0:
        pass
        # print('Alerting OU6 on', len(OU6_Alert_df), 'size\n', OU6_Alert_df.head(5))
    else:
        print('No days met the OU6 thresholds')
        # print(df.head(10) )
        return None
    return OU6_Alert_df


def OU6_clean(df, city_obj):
    '''Cleans the messy DataFrame from OU6_Analyze. The column names must
    match exactly with the columns in the Snowflake Table or Snowflake
    controller will raise SQL errors when written.
    Returns the cleaned pd.DataFrame
    :param df: pd.DataFrame from OU6_Analyze
    :rtype: pd.DataFrame
    '''
    # print('Cleaning')
    df = df.copy()
    df.rename(columns={
        'target_date' : 'date_affected',
        'unit_count' : 'unit_count_segment',
        'sonder_unbooked_adr' : 'ou6_sonder_unbooked_adr',
        'avg_hotel_price' : 'ou6_median_hotel_price',
        'price_ratio' : 'ou6_ratio_price',
    }, inplace=True)

    df['reported_at'] = dt.datetime.now()
    df['alert_type'] = 'OU6'
    df['alert_name'] = 'Mispriced-Hotel high DBA'
    df.loc[df.dba <= 120, 'alert_name'] = 'Mispriced-Hotel low DBA'
    # df['city_id'] = city_obj.city_id
    # df['city'] = city_obj.city_name
    df['ym_assigned'] = city_obj.ym_assigned

    df.drop([
        'bc_target', 'severity', 'sonder_or'
        # 'price_ratio', 'sonder_unbooked_adr', 'avg_hotel_price',
        ], inplace=True, axis=1)
    # ~~ To remove neighborhoods with known bad comps
    # ~~#no_phx = (df.city == 'Phoenix') & (df.neighborhood == 'Midtown')
    # ~~#no_nsh = (df.city == 'Nashville') & (df.neighborhood == 'Midtown')
    # ~~#no_aus = (df.city == 'Austin') & (df.neighborhood == 'East Austin')
    # ~~#no_chi = (df.city == 'Chicago') & (df.neighborhood == 'Wicker Park')
    # ~~#df = df[ ~( no_phx | no_nsh | no_aus | no_chi ) ]
    return df


def OU6_check_duplicates(df, city_obj):
    ''' Checks for duplicate rows already in YM_ALERTS by comparing key columns.
    Presently, I see no way to make this work for OU6

    Returns pd.DataFrame of new alerts not yet contained in YM_ALERTS
    :param df: pd.DataFrame from OU6_clean()
    :param eng: Snowflake_controller.engine attribute
    :rtype: pd.DataFrame
    '''
    # print('Proposing %i new alerts'%len(df))
    history_query = HISTORY_SQL.format(rmp_db, ALERT_NAME, city_obj.city_name)
    history = DWH.query_to_df(history_query)
    history.columns = history.columns.str.lower()
    history = history.loc[:, df.columns].copy()
    history.set_index(['city'], drop=False, inplace=True)  # So pd index doesn't get confused

    history.reported_at = history.reported_at.map(clean_date)
    hdups = (history.reported_at == todays_date_no_tz)
    # keeping only today's date

    history = history[hdups]
    tdf = df.copy()
    tdf = tdf.append(history)
    tdf.date_affected = pd.to_datetime(tdf.date_affected)
    tdf = tdf.drop_duplicates(keep=False, subset=['date_affected', 'city', 'br_count', 'suggestion'])

    df = df.loc[df.index.isin(tdf.index), :]
    if len(df) > 0:
        print(len(df), 'New values\n', df.sort_values('date_affected').head())
    else:
        print('No new OU6 alerts')
    return df


def OU6_write(df, city_obj):
    ''' Simple wrapper to write to Snowflake (should add S3 upload)
    :param df: 'cleaned' pd.DataFrame
    '''
    table_schema = {
        'database': rmp_db,
        'schema': 'rm_platform',
        'tablename': 'ym_alerts'
    }
    DWH.insert_from_df(df=df, schema=table_schema, if_exists='append')


def OU6_package(city_obj):
    ''' Wraps the relevant alert functions together
    :param city_obj: the city_obj data
    :param eng: Snowflake_controller.engine attribute
    '''
    new_alerts = OU6_analyze(city=city_obj)
    if new_alerts is None: return None
    clean_alerts = OU6_clean(df=new_alerts, city_obj=city_obj)
    fresh_alerts = OU6_check_duplicates(df=clean_alerts, city_obj=city_obj)
    if fresh_alerts is None: return None
    OU6_write(df=fresh_alerts, city_obj=city_obj)
