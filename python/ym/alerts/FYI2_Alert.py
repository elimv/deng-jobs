import os
import jinja2
import pandas as pd
import numpy as np
import datetime as dt
from dengbase.sonder_snowflake import SonderSnowflake

ALERT_NAME = "FYI2"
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
# FOR ALERT FYI2 ####
########################################
def FYI2_analyze(city):
    ''' Does the heavy lifting to analyze FYI2.
    Checks against Sonder comps that are available.
    Returns a list of FYI2 alerts w/ 'messy' columns.

    :param city: city object containing city info
    :rtype: pd.DataFrame
    '''
    # Some data validation
    # assert (city.fyi2_percent_thresh <= 1 and city.fyi2_percent_thresh >= 0), \
    # '''ERROR: FYI2 Threshold={pthresh} should be between 0.0 and 1.0,
    # as a percent!'''.format(pthresh=city.fyi2_percent_thresh)
    # assert (city.fyi2_day_horizon >= 0),  \
    # "ERROR: FYI2 horizon={horizon} must be positive".format(horizon=city.fyi2_day_horizon)
    # assert (city.max_comps_dist >= 0),  \
    # 'ERROR: on FYI2 comp distance={dist}'.format(dist=comparables_distance)

    # On second thought, this should not bomb out so severely for such a simple input error!
    # Query does 90% of the lifting
    dir_path = os.path.dirname(os.path.realpath(__file__))
    (base_dir, alerts) = os.path.split(dir_path)
    query_path = str(base_dir) + '/queries/'
    query_file = ALERT_NAME + '.sql'
    sql_to_exec = jinja2.Template(_read_file(query_path, query_file)).render(city_name=city.city_name,
                                                                             horizon=city.fyi2_day_horizon,
                                                                             comparables_distance=city.max_comps_dist,
                                                                             prod_repl_db=prod_repl_db,
                                                                             dwh_db=dwh_db,
                                                                             rmp_db=rmp_db)
    df = DWH.query_to_df(sql_to_exec)
    df.columns = df.columns.str.lower()

    # inits
    df['fyi2_adr_ratio'] = 1.0
    df['number_comparables'] = -1
    df['suggestion'] = ''

    # funnel to larger segments
    building_valids = (df.adr_build_unbook > 0) & (df.units_unbook_building > 1)
    neighborhood_valids = (df.adr_neib_unbook > 0) & (df.units_unbook_neib > 1)
    no_valids = ~(building_valids | neighborhood_valids)
    df.loc[building_valids, 'fyi2_adr_ratio'] = 1.*df.price_current / df.adr_build_unbook
    df.loc[building_valids, 'number_comparables'] = df.units_unbook_building.copy()
    df.loc[(~building_valids) & neighborhood_valids, 'fyi2_adr_ratio'] = 1. * df.price_current / df.adr_neib_unbook
    df.loc[(~building_valids) & neighborhood_valids, 'number_comparables'] = df.units_unbook_neib.copy()
    df.loc[no_valids, 'fyi2_adr_ratio'] = 1. * df.price_current / df.compset_adr
    df.loc[no_valids, 'number_comparables'] = df.units_in_comp
    df.loc[no_valids & (df.units_in_neib > 3), 'fyi2_adr_ratio'] = 1. * df.price_current / df.adr_neib_all
    df.loc[no_valids & (df.units_in_neib > 3), 'number_comparables'] = df.units_in_neib.copy()
    df.loc[no_valids & (df.units_in_building > 3), 'fyi2_adr_ratio'] = 1. * df.price_current / df.adr_build_all
    df.loc[no_valids & (df.units_in_building > 3), 'number_comparables'] = df.units_in_building.copy()

    # df.to_csv( './allCancells_%s.csv'%(city.city_name) )
    # return
    # print('Possible alert rows are\n', df.iloc[:, :11][df.unit_id == 3060 ])
    # print('cont. alert rows are\n', df.iloc[:,11:][df.unit_id == 3060 ])
    FYI2_Alert_df = df[np.abs(1.0 - df.fyi2_adr_ratio) >= city.fyi2_percent_thresh].copy()

    # Make recommendation
    overpriced = FYI2_Alert_df['fyi2_adr_ratio'] > 1
    underpriced = FYI2_Alert_df['fyi2_adr_ratio'] < 1
    FYI2_Alert_df.loc[:, 'price_suggestion'] = FYI2_Alert_df.price_current / FYI2_Alert_df.fyi2_adr_ratio
    FYI2_Alert_df.loc[overpriced, 'suggestion'] = FYI2_Alert_df.loc[overpriced, 'price_suggestion'].copy().apply(lambda x: '$%0.2f new unit price' % x)
    FYI2_Alert_df.loc[underpriced, 'suggestion'] = FYI2_Alert_df.loc[underpriced, 'price_suggestion'].copy().apply(lambda x: '$%0.2f new unit price' % x)

    # print('Triggered alert rows are\n', FYI2_Alert_df.iloc[:,:11])
    # print('cont. alert rows are\n', FYI2_Alert_df.iloc[:,11:] )
    # print('cont.2 alert rows are\n', FYI2_Alert_df[:,20:])
    # assert 0, FYI2_Alert_df.head(2)
    return FYI2_Alert_df


def FYI2_clean(df, city_obj):
    '''Cleans the messy DataFrame from FYI2_Analyze. The column names must
    match exactly with the columns in the Snowflake Table or Snowflake
    controller will raise SQL errors when written.
    Returns the cleaned pd.DataFrame
    :param df: pd.DataFrame from FYI2_Analyze
    :rtype: pd.DataFrame
    '''
    # print('Cleaning')
    df = df.copy()
    df['reported_at'] = dt.datetime.now()
    df['alert_type'] = 'FYI2'
    df['alert_name'] = 'Cancellation Alert'
    df['city_id'] = city_obj.city_id
    df['city'] = city_obj.city_name
    df['ym_assigned'] = city_obj.ym_assigned
    # df.drop('average_daily_rate', inplace=True, axis=1)
    # df.drop('br_count', inplace=True, axis=1)
    df.drop('days_since_cancelled', inplace=True, axis=1)
    df.drop('price_current', inplace=True, axis=1)

    df.drop('units_unbook_building', inplace=True, axis=1)
    df.drop('units_in_building', inplace=True, axis=1)
    df.drop('units_unbook_neib', inplace=True, axis=1)
    df.drop('units_in_neib', inplace=True, axis=1)
    df.drop('units_in_comp', inplace=True, axis=1)

    df.drop('adr_build_unbook', inplace=True, axis=1)
    df.drop('adr_build_all', inplace=True, axis=1)
    df.drop('adr_neib_unbook', inplace=True, axis=1)
    df.drop('adr_neib_all', inplace=True, axis=1)
    df.drop('compset_adr', inplace=True, axis=1)
    df.rename(columns={'dt': 'date_affected'}, inplace=True)
    df['date_affected'] = pd.to_datetime(df.date_affected).apply(lambda dd: dd.strftime('%Y-%m-%d'))
    return df


def FYI2_check_duplicates(df, city_obj):
    ''' Checks for duplicate rows already in YM_ALERTS by comparing key columns
    Returns pd.DataFrame of new alerts not yet contained in YM_ALERTS
    :param df: pd.DataFrame from OU5_clean()
    :rtype: pd.DataFrame
    '''
    history_query = HISTORY_SQL.format(rmp_db, ALERT_NAME, city_obj.city_name)
    history = DWH.query_to_df(history_query)
    history.columns = history.columns.str.lower()
    history = history.loc[:, df.columns].copy()
    history.set_index(['internal_ref'], drop=False, inplace=True)
    tdf = df.copy()
    tdf = tdf.append(history)
    tdf.date_affected = pd.to_datetime(tdf.date_affected).apply(lambda dd: dd.strftime('%Y-%m-%d'))
    tdf.reported_at = pd.to_datetime(tdf.reported_at).apply(lambda dd: dd.strftime('%Y-%m-%d'))
    tdf['unit_id'] = tdf.unit_id.astype(int)
    # print('With historic\n', tdf.sort_values('building_id').head())
    tdf = tdf.drop_duplicates(keep=False, subset=['inquiry_id'])
    # print('Dropped duplicates\n', tdf)
    df = df.loc[df.index.isin(tdf.index), :]
    if len(df) > 0:
        print('New FYI2 values\n', df.sort_values('building_id').head())
    else:
        print('No new FYI2 alerts')
    return df


def FYI2_write(df, city_obj):
    ''' Simple wrapper to write to Snowflake (should add S3 upload)
    :param df: 'cleaned' pd.DataFrame
    '''
    table_schema = {
        'database': rmp_db,
        'schema': 'rm_platform',
        'tablename': 'ym_alerts'
    }
    DWH.insert_from_df(df=df, schema=table_schema, if_exists='append')


def FYI2_package(city_obj):
    ''' Wraps the relevant alert functions together
     :param city_obj: the city_obj data
     '''
    new_alerts = FYI2_analyze(city=city_obj)
    clean_alerts = FYI2_clean(df=new_alerts, city_obj=city_obj)
    fresh_alerts = FYI2_check_duplicates(df=clean_alerts, city_obj=city_obj)
    if fresh_alerts is None: return None
    FYI2_write(df=fresh_alerts, city_obj=city_obj)
