import os
import jinja2
import pandas as pd
import datetime as dt
from dengbase.sonder_snowflake import SonderSnowflake

ALERT_NAME = "OU4"
rmp_db = str(os.getenv('RMP_DB')).lower()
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
# FOR ALERT OU4 ####
########################################

def OU4_analyze(city):
    ''' Does the heavy lifting to analyze OU4.
    Neighborhood vs Building+BR occupancies.
    Returns a list of OU4 alerts w/ 'messy' columns.

    :param city: city object containing city info
    :param snow_eng: .engine from snowflake controller
    :rtype: pd.DataFrame
    '''
    dir_path = os.path.dirname(os.path.realpath(__file__))
    (base_dir, alerts) = os.path.split(dir_path)
    query_path = str(base_dir) + '/queries/'
    query_file = ALERT_NAME + '.sql'
    sql_to_exec = jinja2.Template(_read_file(query_path, query_file)).render(city_name=city.city_name,
                                                                             dwh_db=dwh_db)
    df = DWH.query_to_df(sql_to_exec)
    df.columns = df.columns.str.lower()
    df['target_date'] = pd.to_datetime(df.target_date)
    thresholds = ((abs(df.compset_price_change) > .3) & (df.number_hotels_changed > 2))
    df = df[thresholds]

    if len(df) < 1:
        print('OU4 query is empty')
        return None
    # print('The OU4 sql output looks like\n', df.head(3))

    OU4_Alert_df = df.copy()
    if len(OU4_Alert_df) > 0:
        pass
        # print('Checking Alert on', len(OU4_Alert_df), 'size\n', OU4_Alert_df)
    else:
        print('No days met the OU4 thresholds')
        # print(df.head(10) )
        return None
    return OU4_Alert_df


def OU4_clean(df, city_obj):
    '''Cleans the messy DataFrame from OU4_Analyze. The column names must
    match exactly with the columns in the Snowflake Table or Snowflake
    controller will raise SQL errors when written.
    Returns the cleaned pd.DataFrame
    :param df: pd.DataFrame from OU4_Analyze
    :rtype: pd.DataFrame
    '''
    # print('Cleaning')
    df = df.copy()
    df.rename(columns={
        'target_date' : 'date_affected',
        'mega_neighborhood' : 'neighborhood',
        'last_adr' : 'ou4_last_adr',
        'current_adr' : 'ou4_current_adr',
        'compset_price_change' : 'ou4_compset_price_change',
        'compset_size' : 'ou4_compset_size',
        'number_hotels_changed' : 'ou4_number_hotels_changed',
        }, inplace=True)

    df['reported_at'] = dt.datetime.now()
    df['alert_type'] = 'OU4'
    df['alert_name'] = 'Hotel Price Change'
    df['city_id'] = city_obj.city_id
    df['city'] = city_obj.city_name
    df['ym_assigned'] = city_obj.ym_assigned
    return df


def OU4_check_duplicates(df, city_obj):
    ''' Checks for duplicate rows already in YM_ALERTS by comparing key columns.
    Presently, I see no way to make this work for OU4

    Returns pd.DataFrame of new alerts not yet contained in YM_ALERTS
    :param df: pd.DataFrame from OU4_clean()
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
    tdf.date_affected = tdf.date_affected.map(clean_date)
    tdf.reported_at = tdf.reported_at.map(clean_date)
    tdf.city = tdf.city.astype('str')
    tdf.neighborhood = tdf.neighborhood.astype('str')
    # tdf.br_count = tdf.br_count.astype('int')
    tdf = tdf.drop_duplicates(keep=False, subset=['date_affected', 'city', 'neighborhood'])  # ,'br_count'])

    df = df.loc[df.index.isin(tdf.index), :]
    if len(df) > 0:
        print(len(df), 'New values\n', df.sort_values('date_affected').head())
    else:
        print('No new OU4 alerts')

    return df


def OU4_write(df, city_obj):
    ''' Simple wrapper to write to Snowflake (should add S3 upload)
    :param df: 'cleaned' pd.DataFrame
    '''
    table_schema = {
        'database': rmp_db,
        'schema': 'rm_platform',
        'tablename': 'ym_alerts'
    }
    DWH.insert_from_df(df=df, schema=table_schema, if_exists='append')


def OU4_package(city_obj):
    ''' Wraps the relevant alert functions together
    :param city_obj: the city_obj data
    :param eng: Snowflake_controller.engine attribute
    '''
    new_alerts = OU4_analyze(city=city_obj)
    if new_alerts is None:
        print('Nothing read from sql')
        return None
    if len(new_alerts) < 1: return None
    clean_alerts = OU4_clean(df=new_alerts, city_obj=city_obj)
    fresh_alerts = OU4_check_duplicates(df=clean_alerts, city_obj=city_obj)
    if fresh_alerts is None: return None
    OU4_write(df=fresh_alerts, city_obj=city_obj)
