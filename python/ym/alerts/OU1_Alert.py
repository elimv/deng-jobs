import os
import jinja2
import pandas as pd
import datetime as dt
from dengbase.sonder_snowflake import SonderSnowflake

ALERT_NAME = "OU1"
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
# FOR ALERT OU1 ####
########################################

def OU1_analyze(city):
    ''' Does the heavy lifting to analyze OU1.
    occupancy alert 1 is: Pickup vs booking curve pickup
    Returns a list of OU1 alerts w/ 'messy' columns.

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
    df['building_id'] = df.loc[:, 'building_id'].astype(int)
    # print('Segment-OR\n', df)

    if len(df) < 1:
        print('OU1 query is empty')
        return None
    # print('The OU1 sql output looks like\n', df.head(3))

    # 4 Compute over-under and thresholds
    above_BC = (df.t0_occupancy >= df.bc_target)
    below_BC = (df.t0_occupancy < df.bc_target)

    valid_at3 = above_BC & (df.t3_difference > 0.11)
    valid_bt3 = below_BC & (df.t3_difference < -0.08)
    valid_at7 = above_BC & (df.t7_difference > 0.11)
    valid_bt7 = below_BC & (df.t7_difference < -0.12)

    # print('t3 totals, above: %i and below %i'%(np.sum(valid_at3), np.sum(valid_bt3)) )
    # print('t7 totals, above: %i and below %i'%(np.sum(valid_at7), np.sum(valid_bt7)) )

    # If you want an output plot to analyze the distribution
    #  import matplotlib.pyplot as plt
    #  freq, bins = np.histogram(df.t3_difference[above_BC], bins=50)
    #  plt.plot(bins[:-1], freq, label='t3-above')
    #  freq, bins = np.histogram(df.t3_difference[below_BC], bins=50)
    #  plt.plot(bins[:-1], freq, label='t3-below')
    #  freq, bins = np.histogram(df.t7_difference[above_BC], bins=50)
    #  plt.plot(bins[:-1], freq, label='t7-above')
    #  freq, bins = np.histogram(df.t7_difference[below_BC], bins=50)
    #  plt.plot(bins[:-1], freq, label='t7-below')
    #
    #  plt.axvline(0.11, linestyle='--', color='k', linewidth=3)
    #  plt.axvline(-0.11, linestyle='--', color='k', linewidth=3)
    #
    #  plt.xlabel('Percentage points difference')
    #  plt.ylabel('Frequency')
    #  plt.legend()
    #  plt.show()
    #  exit(1)

    df['t3_flag'] = valid_at3 | valid_bt3
    df['t7_flag'] = valid_at7 | valid_bt7
    df.loc[df.t3_flag, 'alert_name'] = 'T3 Pickup vs BC'
    df.loc[df.t7_flag, 'alert_name'] = 'T7 Pickup vs BC'
    df.loc[(df.t3_flag & df.t7_flag), 'alert_name'] = 'T3&7 Pickup vs BC'
    OU1_Alert_df = df[valid_at3 | valid_bt3 | valid_at7 | valid_bt7].copy()

    # I suggest lowering prices if below BC
    def ou1_suggestion(dbc):
        if dbc < 0:
            return 'Lower price 5 or 10% for pickup'
        elif dbc > 0:
            return 'Raise price 5 or 10% due to pickup'

    OU1_Alert_df.loc[:, 'suggestion'] = OU1_Alert_df.loc[:, 't3_difference'].apply(ou1_suggestion)

    if len(OU1_Alert_df) > 0:
        pass
        # print('Alerting on', len(OU1_Alert_df), 'size\n', OU1_Alert_df)
    else:
        print('No days met the OU1 thresholds')
        # print(df.head(10) )
        return None
    return OU1_Alert_df


def OU1_clean(df, city_obj):
    '''Cleans the messy DataFrame from OU1_Analyze. The column names must
    match exactly with the columns in the Snowflake Table or Snowflake
    controller will raise SQL errors when written.
    Returns the cleaned pd.DataFrame
    :param df: pd.DataFrame from OU1_Analyze
    :rtype: pd.DataFrame
    '''
    # print('Cleaning')
    df = df.copy()
    df.rename(columns={
        'target_date': 'date_affected',
        'unit_count': 'unit_count_segment',
        'actual_t3_pickup': 'ou1_actual_t3_pickup',
        'actual_t7_pickup': 'ou1_actual_t7_pickup',
        'expected_t_3_pickup': 'ou1_expected_t3_pickup',
        'expected_t_7_pickup': 'ou1_expected_t7_pickup',
        't3_difference': 'ou1_t3_difference',
        't7_difference': 'ou1_t7_difference',
        't0_occupancy': 'ou1_t0_occupancy',
        't3_occupancy': 'ou1_t3_occupancy',
        't7_occupancy': 'ou1_t7_occupancy',
        }, inplace=True)

    df['reported_at'] = dt.datetime.now()
    df['alert_type'] = 'OU1'
    df['city_id'] = city_obj.city_id
    df['city'] = city_obj.city_name
    df['ym_assigned'] = city_obj.ym_assigned
    df.drop(['bc_target', 't3_flag', 't7_flag'], inplace=True, axis=1)
    return df


def OU1_check_duplicates(df, city_obj):
    ''' Checks for duplicate rows already in YM_ALERTS by comparing key columns.
    Presently, I see no way to make this work for OU1

    Returns pd.DataFrame of new alerts not yet contained in YM_ALERTS
    :param df: pd.DataFrame from OU1_clean()
    :rtype: pd.DataFrame
    '''
    # print('Possible values\n', df.sort_values('building_id').head())
    print('Proposing %i new alerts' % len(df))
    history_query = HISTORY_SQL.format(rmp_db, ALERT_NAME, city_obj.city_name)
    history = DWH.query_to_df(history_query)
    history.columns = history.columns.str.lower()
    history = history.loc[:, df.columns].copy()
    history.set_index(['city'], drop=False, inplace=True)  # So index doesn't get confused

    def clean_date(ddt):
        return pd.to_datetime(ddt).strftime('%Y-%m-%d')

    history.reported_at = history.reported_at.map(clean_date)
    hdups = (history.reported_at == todays_date_no_tz)
    history = history[hdups]

    tdf = df.copy()
    tdf = tdf.append(history)
    tdf.date_affected = pd.to_datetime(tdf.date_affected)
    tdf = tdf.drop_duplicates(keep=False, subset=['date_affected', 'city', 'br_count', 'suggestion'])

    df = df.loc[df.index.isin(tdf.index), :]
    if len(df) > 0:
        print(len(df), 'New values\n', df.sort_values('date_affected').head())
    else:
        print('No new OU1 alerts')

    return df


def OU1_write(df, city_obj):
    ''' Simple wrapper to write to Snowflake (should add S3 upload)
    :param df: 'cleaned' pd.DataFrame
    '''
    table_schema = {
        'database': rmp_db,
        'schema': 'rm_platform',
        'tablename': 'ym_alerts'
    }
    DWH.insert_from_df(df=df, schema=table_schema, if_exists='append')


def OU1_package(city_obj):
    ''' Wraps the relevant alert functions together
    :param city_obj: the city_obj data
    '''
    new_alerts = OU1_analyze(city=city_obj)
    if new_alerts is None: return None
    clean_alerts = OU1_clean(df=new_alerts, city_obj=city_obj)
    fresh_alerts = OU1_check_duplicates(df=clean_alerts, city_obj=city_obj)
    if fresh_alerts is None: return None
    OU1_write(df=fresh_alerts, city_obj=city_obj)
