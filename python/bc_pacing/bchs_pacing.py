import pandas as pd
import datetime as dt

from sonder_snowflake import SonderSnowflake

snow_control = SonderSnowflake(database='prod_repl',
                               schema='flatbook',
                               user=os.getenv('SNOWFLAKE_USER'),
                               password=os.getenv("SNOWFLAKE_PASSWORD"))

todays_date_no_tz = pd.to_datetime(
    pd.to_datetime('now').tz_localize('UTC').tz_convert('America/Los_Angeles').strftime('%Y-%m-%d')) + pd.Timedelta(13,
                                                                                                                    'h')
todays_date_no_tz = todays_date_no_tz.strftime('%Y-%m-%d')


########################################
########################################


def create_table():
    with open('./create_table.sql') as f:
        create_table = f.read() 
    snow_control.execute(create_table)
    LOG.info('creating table'.format(table))

def pacing_analyze(snow_eng):

    with open('./Pacing_HS_by_DBA.sql') as f:
        query = f.read()
        df = pd.read_sql(query, snow_eng)
        df['target_date'] = pd.to_datetime(df.target_date)
        df['building_id'] = df.loc[:, 'building_id'].astype(int)

        if (len(df) < 1):
            print('query is empty')
            return None

    if (len(df) > 0):
        pass
    else:
        print('No results')
        return None

    return df

def pacing_clean(df, eng):
    df = df.copy()
    df.rename(columns={
        'building_ref_adj': 'building'
    }, inplace=True)

    df['snapshot_date'] = dt.datetime.now()

    return df


def write(df, eng):
    df.to_sql('bc_pacing_by_dba', schema='dashboards', \
              con=eng, index=False, if_exists='append', index_label=None)

def package(snow_eng):
    new_rows = pacing_analyze(snow_eng)
    if new_rows is None: return None
    clean_rows = pacing_clean(new_rows, snow_eng)
    write(clean_rows, snow_eng)
