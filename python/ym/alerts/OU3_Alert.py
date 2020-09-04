import os
import jinja2
import pandas as pd
import datetime as dt
from dengbase.sonder_snowflake import SonderSnowflake

ALERT_NAME = "OU3"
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
# FOR ALERT OU3 ####
########################################

def OU3_analyze(city):
    ''' Does the heavy lifting to analyze OU3.
    Returns a list of OU3 alerts w/ 'messy' columns.

    :param city: city object containing city info
    :rtype: pd.DataFrame
    '''

    # Some data validation
    # On second thought... I would really prefer this does not bomb out and stop running!
    dir_path = os.path.dirname(os.path.realpath(__file__))
    (base_dir, alerts) = os.path.split(dir_path)
    query_path = str(base_dir) + '/queries/'
    query_file = ALERT_NAME + '.sql'
    sql_to_exec = jinja2.Template(_read_file(query_path, query_file)).render(city_name=city.city_name,
                                                                             prod_repl_db=prod_repl_db,
                                                                             rmp_db=rmp_db)
    df = DWH.query_to_df(sql_to_exec)
    df.columns = df.columns.str.lower()
    df['target_date'] = pd.to_datetime(df.target_date)
    df['building_id'] = df.building_id.astype(int)
    # print('Segment-OR\n', df)

    if len(df) < 1:
        print('OU3 query is empty')
        return None

    # city_agg cdf for parallel analysis
    city_agg = ['target_date', 'dba', 'br_count', 'city', 'city_id']
    gcdf = df.groupby(city_agg)
    cdf = gcdf.sum().loc[:, ['total_occupancy_t_0', 'total_availability_t_0']]
    cdf['city_or'] = cdf.total_occupancy_t_0 / cdf.total_availability_t_0

    cdf = cdf.drop(['total_occupancy_t_0', 'total_availability_t_0'], axis=1)
    df = df.merge(cdf, on=city_agg)
    # print('City agg\n', df.head(6))

    # Finds BOOKING CURVE
    ou5_bc_file = 'OU5_BC.sql'
    ou5_bc_sql_to_exec = jinja2.Template(_read_file(query_path, ou5_bc_file)).render(city_name=city.city_name,
                                                                                     dba_cutoff=0,
                                                                                     rmp_db=rmp_db)
    bc_df = DWH.query_to_df(ou5_bc_sql_to_exec)
    bc_df.columns = bc_df.columns.str.lower()
    bc_df['target_date'] = pd.to_datetime(bc_df.target_date)
    if len(bc_df) < 1:
        print('Unable to read booking curve for OU3, skipping', city.city_name)
        return None
    # print('BC read\n', bc_df.head(6))

    df = df.merge(bc_df, on=([city_agg[0]] + city_agg[2:]))
    # print('BC joined\n', df.head(6))

    city_df = df[df.dba > 30]
    df = df[df.dba < 40]  # comfortably higher than 30+size=5

    df['delta_to_bc'] = df.occ_rate - df.bc_target
    city_df.loc[city_df.dba > 30, 'delta_to_bc'] = city_df.city_or - city_df.bc_target

    def def_over_under(x):
        if abs(x) < 0.00001: return 0
        return int(round(x / abs(x)))

    df['over_under'] = df.delta_to_bc.apply(def_over_under)
    city_df['over_under'] = city_df.delta_to_bc.apply(def_over_under)

    df.loc[(abs(df.delta_to_bc) < 0.05), 'over_under'] = 0
    city_df.loc[(abs(city_df.delta_to_bc) < 0.10), 'over_under'] = 0

    city_df.drop([
        'building_id',
        'building_ref_adj',
        'neighborhood',
        'neighborhood_id',
        'occ_rate',
        'total_occupancy_t_0',
        'total_availability_t_0',
    ], inplace=True, axis=1)
    city_df['building_ref_adj'] = city.city_name
    city_df.drop_duplicates(subset=['city', 'dba'], keep='first', inplace=True)
    city_df['dba_idx'] = city_df.dba.copy()
    city_df.set_index('dba_idx', inplace=True)

    df['dsum'] = 0
    city_df['dsum'] = 0
    df['flagged'] = 0
    city_df['flagged'] = 0

    def find_window_trend(df, dba, size=3, is_city_df=False):
        dsum = 'dsum'

        window_min = dba
        window_max = dba + size
        # print('Window min', window_min, 'window max', window_max)
        wind_valid = (df.dba >= window_min) & (df.dba < window_max)

        group_df = df[wind_valid].groupby(['building_ref_adj', 'br_count'])['over_under'].sum()
        group_df = group_df.reset_index(drop=False)
        group_df = group_df.rename(columns={'over_under': dsum})
        group_df['dba'] = dba

        if len(group_df) < 1: return df

        if is_city_df:
            df.loc[df.dba == dba, dsum] = group_df.loc[0, 'dsum']
            # if (dba > 29) and (dba<35):
            # print('wind valids\n', df[wind_valid])
            # print('df[dba]\n', df[ df.dba == dba ] )
            flag_these = (abs(df.dsum) >= size) & (df.dba == dba)
            df.loc[flag_these, 'flagged'] = 1
            return df

        tdf = df.merge(group_df, on=['dba', 'building_ref_adj', 'br_count'], how='left', suffixes=('_l', ''))
        df.loc[df.dba == dba, dsum] += tdf.loc[tdf.dba == dba, dsum]

        flag_these = (abs(df.dsum) >= size) & (df.dba == dba)
        df.loc[flag_these, 'flagged'] = 1

        return df

    for dba in range(1, city_df.dba.max()):

        if dba <= 14:
            size = 3
        elif dba <= 30:
            size = 5
        elif dba <= 60:
            size = 7
        elif dba <= 90:
            size = 10
        else:
            size = 14

        if dba <= 30:
            df = find_window_trend(df, dba, size)
        else:
            if len(city_df) > 1:
                city_df = find_window_trend(city_df, dba, size, True)

    # print('df is now\n', df)
    # print('city_df is now\n', city_df)

    # print('and for higher DBA\n',  city_df[ abs(city_df.dsum) >= 7] )
    # print('matches?\n', city_df[ (city_df.dba >= 30) & (city_df.dba < 45) ] )

    OU3_Alert_df = pd.concat([df, city_df], sort=False)
    OU3_Alert_df = OU3_Alert_df[OU3_Alert_df.flagged == 1]

    # don't think this is actually necessary here
    # OU3_Alert_df['city_scale'] = 0
    # OU3_Alert_df.loc[OU3_Alert_df.dba > 30 ,'city_scale'] = 1

    def ou3_suggestion(dsum):
        base = 'price for next %i days' % abs(dsum)
        if dsum < 0: return 'Lower ' + base
        if dsum > 0: return 'Raise ' + base

    OU3_Alert_df['suggestion'] = OU3_Alert_df.dsum.apply(ou3_suggestion)

    if len(OU3_Alert_df) > 0:
        pass
        print('Alerting on', len(OU3_Alert_df), 'size\n')  # , OU3_Alert_df)
    else:
        print('No days met the OU3 thresholds (of %i)' % len(df))
        # print(today_df.head(10) )
        return None

    return OU3_Alert_df


def OU3_clean(df, city_obj):
    '''Cleans the messy DataFrame from OU3_Analyze. The column names must
    match exactly with the columns in the Snowflake Table or Snowflake
    controller will raise SQL errors when written.
    Returns the cleaned pd.DataFrame
    :param df: pd.DataFrame from OU3_Analyze
    :rtype: pd.DataFrame
    '''
    # print('Cleaning')
    df = df.copy()
    df.rename(columns={
        'target_date': 'date_affected',
        'avail_seg': 'unit_count_segment',
    }, inplace=True)

    df['reported_at'] = dt.datetime.now()
    df['alert_type'] = 'OU3'
    df['alert_name'] = 'Occ vs BC'
    df['city_id'] = city_obj.city_id
    df['city'] = city_obj.city_name
    df['ym_assigned'] = city_obj.ym_assigned
    df['unit_count_segment'] = df.total_occupancy_t_0 + df.total_availability_t_0

    df.drop([
        'total_occupancy_t_0', 'total_availability_t_0',
        'occ_rate', 'city_or', 'bc_target', 'delta_to_bc',
        'over_under', 'dsum', 'flagged'
        ], inplace=True, axis=1)

    # city > city_name
    df['city_name'] = city_obj.city_name
    df.drop(['city_name'], inplace=True, axis=1)
    return df


def OU3_check_duplicates(df, city_obj):
    ''' Checks for duplicate rows already in YM_ALERTS by comparing key columns.
    Presently, I see no way to make this work for OU3

    Returns pd.DataFrame of new alerts not yet contained in YM_ALERTS
    :param df: pd.DataFrame from OU3_clean()
    :rtype: pd.DataFrame
    '''
    history_query = HISTORY_SQL.format(rmp_db, ALERT_NAME, city_obj.city_name)
    history = DWH.query_to_df(history_query)
    history.columns = history.columns.str.lower()
    history = history.loc[:, df.columns]
    history.set_index(['city'], drop=False, inplace=True)  # So index doesn't get confused

    def clean_date(ddt):
        return pd.to_datetime(ddt).strftime('%Y-%m-%d')

    history.reported_at = history.reported_at.map(clean_date)
    hdups = (history.reported_at == todays_date_no_tz)

    history = history[hdups]
    tdf = df.copy()
    tdf = tdf.append(history)
    tdf.date_affected = pd.to_datetime(tdf.date_affected)
    tdf = tdf.drop_duplicates(keep=False, subset=['date_affected', 'city', 'br_count', 'dba', 'suggestion'])

    df = df.loc[df.index.isin(tdf.index), :]
    if len(df) > 0:
        print(len(df), 'New values\n', df.sort_values('date_affected').head())
    else:
        print('No new OU3 alerts')
    return df


def OU3_write(df, city_obj):
    ''' Simple wrapper to write to Snowflake (should add S3 upload)
    :param df: 'cleaned' pd.DataFrame
    '''
    table_schema = {
        'database': rmp_db,
        'schema': 'rm_platform',
        'tablename': 'ym_alerts'
    }
    DWH.insert_from_df(df=df, schema=table_schema, if_exists='append')


def OU3_package(city_obj):
    ''' Wraps the relevant alert functions together
    :param city_obj: the city_obj data
    '''
    if dt.date.today().isoweekday() != 1:
        print('OU3 only runs on Mondays')
        return None
    new_alerts = OU3_analyze(city=city_obj)
    if new_alerts is None: return None
    clean_alerts = OU3_clean(df=new_alerts, city_obj=city_obj)
    fresh_alerts = OU3_check_duplicates(df=clean_alerts, city_obj=city_obj)
    if fresh_alerts is None: return None
    OU3_write(df=fresh_alerts, city_obj=city_obj)
