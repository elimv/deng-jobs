import pandas as pd
import numpy as np
import datetime as dt
from collections import OrderedDict

from sonder_snowflake import SonderSnowflake
snow_control = SonderSnowflake(database='prod_repl',
                                schema='flatbook',
                                user=os.getenv('SNOWFLAKE_USER'),
                                password=os.getenv("SNOWFLAKE_PASSWORD"))

todays_date_no_tz = pd.to_datetime(pd.to_datetime('now').tz_localize('UTC').tz_convert('America/Los_Angeles').strftime('%Y-%m-%d')) + pd.Timedelta(13, 'h')
todays_date_no_tz = todays_date_no_tz.strftime('%Y-%m-%d')

########################################
########################################



def create_table():
  create_table = "CREATE TABLE IF NOT EXISTS
 "DWH"."DASHBOARDS"."BC_PACING_BY_DBA" 
 ("CITY" VARCHAR (128), 
  "CITY_ID" NUMBER (32,0)
  "BUILDING" VARCHAR (128),
  "BUILDING_ID" NUMBER (32,0),
  "BR_COUNT" NUMBER (32,0),
  "NEIGHBORHOOD" VARCHAR (128),
  "DBA" NUMBER (32,0),
  "TARGET_DATE" TIMESTAMP_NTZ (9),
  "EXPECTED_PICKUP" FLOAT,
  "ACTUAL_PICKUP" FLOAT,
  "T0_OCCUPANCY" FLOAT,
  "T7_OCCUPANCY" FLOAT,
  "UNIT_COUNT" NUMBER (32,0),
  "ROOMNIGHT_DEVIATION" FLOAT,
  "WEIGHT" FLOAT,
  "SCORE" FLOAT,
  );"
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

  #print('The output looks like\n', df.head(3))

 
  if ( len(df) > 0 ):
    pass
    #print('Alerting on', len(df), 'size\n', df)
  else:
    print('No results' )
    #print(df.head(10) )
    return None

  return df



def pacing_clean(df, eng):
  #print('Cleaning')
  df = df.copy()
  df.rename(columns={
    'building_ref_adj' : 'building'
    }, inplace=True)

  df['snapshot_date'] = dt.datetime.now()


  return df


# def check_duplicates(df, eng):
 
#   print('Proposing %i new alerts'%len(df))
#   history_query = '''
# select * 
# from "DASHBOARDS"."BC_PACING_BY_DBA"
# '''
#   history = pd.read_sql( history_query, eng)
#   history = history.loc[:, df.columns].copy()

#   def clean_date(ddt):
#     return pd.to_datetime( ddt ).strftime('%Y-%m-%d')
#   history.reported_at = history.reported_at.map(clean_date)
#   hdups = (history.reported_at == todays_date_no_tz)

#   history = history[hdups]


#   tdf = df.copy()

#   tdf = tdf.append(history)
#   tdf.target_date = pd.to_datetime(tdf.target_date)
#   tdf = tdf.drop_duplicates(keep=False, subset=['dba', 'city', 'building', 'br_count','target_date'])

#   df = df.loc[df.index.isin(tdf.index), :]
#   if (len(df) > 0):
#     print(len(df), 'New values\n', df.sort_values('target_date').head())
#   else:
#     print('No new rows')
  
#   return df


def write(df, eng):
        
  df.to_csv( './output.csv') 
  return

  df.to_sql( 'bc_pacing_by_dba', schema='dashboards', \
    con=eng, index=False, if_exists='append', index_label=None)


def package(snow_eng):

  new_rows = pacing_analyze(snow_eng)
  if new_rows is None: return None
  clean_rows = pacing_clean(new_rows, snow_eng)
#   fresh_rows = check_duplicates(clean_alerts, snow_eng)
#   if fresh_rows is None: return None
  write(clean_rows, snow_eng)
