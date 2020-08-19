import pandas as pd
import os
# import numpy as np
# import datetime as dt
# from collections import OrderedDict
from sonder_snowflake import SonderSnowflake

todays_date_no_tz = pd.to_datetime(pd.to_datetime('now').tz_localize('UTC').tz_convert('America/Los_Angeles').strftime('%Y-%m-%d')) + pd.Timedelta(13, 'h')
todays_weekday = todays_date_no_tz.strftime('%A')
todays_date_no_tz = todays_date_no_tz.strftime('%Y-%m-%d')
rmp_db = str(os.getenv('RMP_DB')).upper()
HISTORY_SQL = "SELECT * FROM {}.RM_PLATFORM.YM_ALERTS WHERE DATEDIFF('HOUR', REPORTED_AT, CURRENT_TIMESTAMP) <= 23"

DWH = SonderSnowflake(user=os.environ['SNOWFLAKE_USER'],
                      password=os.environ['SNOWFLAKE_PASSWORD'],
                      warehouse='data_etl',
                      account='yq44389.us-east-1',
                      role='DWH_WRITEREAD',
                      database=rmp_db,
                      schema='RM_PLATFORM')


def alert_check():
    '''
    Check if a reasonable number of alerts were generated today

    :param snow_eng: .engine from snowflake controller
    :rtype: None
    '''

    history_query = HISTORY_SQL.format(rmp_db)
    history = DWH.query_to_df(history_query)
    # print(history.head(20))

    ch = history.groupby('ALERT_TYPE').agg({'ALERT_ID': 'count'})
    print('++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++')
    print('====================================================================')
    print('++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++')
    print('Checking alert outputs')
    print(ch)
    ch = ch.ALERT_ID.to_dict()

    # Series of tests from what I expect in late 2019
    def check_CA1(ch):
        if (ch['CA1'] < 20):
            print('!!!\tNot many CA1 triggered, I only see', ch['CA1'])
        elif (ch['CA1'] > 300):
            print('!!!\tWay too many CA1 triggered, I see', ch['CA1'])
        else:
            print('CA1 seems ok')

    if 'CA1' in ch:
        check_CA1(ch)
    else:
        print('Did not find any CA1')

    def check_OU1(ch):
        if (ch['OU1'] < 10):
            print('!!!\tNot many OU1 triggered, I only see', ch['OU1'])
        elif (ch['OU1'] > 600):
            print('!!!\tWay too many OU1 triggered, I see', ch['OU1'])
        else:
            print('OU1 seems ok')

    if 'OU1' in ch:
        check_OU1(ch)
    else:
        print('Did not find any OU1')

    def check_OU4(ch):
        if (ch['OU4'] < 10):
            print('!!!\tNot many OU4 triggered, I only see', ch['OU4'])
        elif (ch['OU4'] > 600):
            print('!!!\tWay too many OU4 triggered, I see', ch['OU4'])
        else:
            print('OU4 seems ok')

    if 'OU4' in ch:
        check_OU4(ch)
    else:
        print('Did not find any OU4')

    def check_OU5(ch):
        if (ch['OU5'] < 100):
            print('!!!\tNot many OU5 triggered, I only see', ch['OU5'])
        elif (ch['OU5'] > 1200):
            print('!!!\tWay too many OU5 triggered, I see', ch['OU5'])
        else:
            print('OU5 seems ok')

    if 'OU5' in ch:
        check_OU5(ch)
    else:
        print('Did not find any OU5')

    def check_OU6(ch):
        if (ch['OU6'] < 200):
            print('!!!\tNot many OU6 triggered, I only see', ch['OU6'])
        elif (ch['OU6'] > 2000):
            print('!!!\tLots of OU6 triggered, I see', ch['OU6'])
        else:
            print('OU6 seems ok')

    if 'OU6' in ch:
        check_OU6(ch)
    else:
        print('Did not find any OU6')

    def check_BP3(ch):
        if (ch['BP3'] == 0):
            print('!!!\tZero BP3 triggered, which is unlikely')
        elif (ch['BP3'] > 50):
            print('!!!\tToo many BP3 triggered, I see', ch['BP3'])
        else:
            print('BP3 seems ok')

    if 'BP3' in ch:
        check_BP3(ch)
    else:
        print('Did not find any BP3')

    def check_BP1(ch):
        if (ch['BP1'] < 10):
            print('!!!\tNot many BP1 triggered, I only see', ch['BP1'])
        elif (ch['BP1'] > 100):
            print('!!!\tToo many BP1 triggered, I see', ch['BP1'])
        else:
            print('BP1 seems ok')

    if 'BP1' in ch:
        check_BP1(ch)
    else:
        print('Did not find any BP1')

    def check_FYI1(ch):
        if (ch['FYI1'] < 0):
            print('!!!\tZero FYI1 triggered, which is just unlikely')
        elif (ch['FYI1'] > 50):
            print('!!!\tWay too many FYI1 triggered, I see', ch['FYI1'])
        else:
            print('FYI1 seems ok')

    if 'FYI1' in ch:
        check_FYI1(ch)
    else:
        print('Did not find any FYI1')

    def check_FYI2(ch):
        if (ch['FYI2'] == 0):
            print('!!!\tZero FYI2 triggered, which is just unlikely')
        elif (ch['FYI2'] > 50):
            print('!!!\tWay too many FYI2 triggered, I see', ch['FYI2'])
        else:
            print('FYI2 seems ok')

    if 'FYI2' in ch:
        check_FYI2(ch)
    else:
        print('Did not find any FYI2')

    if (todays_weekday != 'Monday'):
        print('Skipping the weekly check')
        return None

    def check_OU3(ch):
        if (ch['OU3'] < 100):
            print('!!!\tNot many OU3 triggered, I only see', ch['OU3'])
        elif (ch['OU3'] > 800):
            print('!!!\tWay too many OU3 triggered, I see', ch['OU3'])
        else:
            print('OU3 seems ok')

    if 'OU3' in ch:
        check_OU3(ch)
    else:
        print('Did not find any OU3')

    def check_BP2(ch):
        if (ch['BP2'] < 10):
            print('!!!\tNot many BP2 triggered, I only see', ch['BP2'])
        elif (ch['BP2'] > 500):
            print('!!!\tToo many BP2 triggered, I see', ch['BP2'])
        else:
            print('BP2 seems ok')

    if 'BP2' in ch:
        check_BP2(ch)
    else:
        print('Did not find any BP2')

    return None