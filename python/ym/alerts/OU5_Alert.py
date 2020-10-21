import os
import jinja2
import pandas as pd
import numpy as np
import datetime as dt
from dengbase.sonder_snowflake import SonderSnowflake

ALERT_NAME = "OU5"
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
# FOR ALERT OU5 ####
########################################

def OU5_analyze(city):
    ''' Does the heavy lifting to analyze OU5.
    Returns a list of OU5 alerts w/ 'messy' columns.

    :param city: city object containing city info
    :param snow_eng: .engine from snowflake controller
    :rtype: pd.DataFrame
    '''
    # Some data validation
    # On second thought... I would really prefer this does not bomb out and stop running!
    # !print('\tCity specific OU5 thresholds are:', city.ou5_min_adr_error, city.ou5_min_occ_error)
    dba_cutoff = 7
    # Start by making a list of the units I'm interested in
    dir_path = os.path.dirname(os.path.realpath(__file__))
    (base_dir, alerts) = os.path.split(dir_path)
    query_path = str(base_dir) + '/queries/'
    sonder_units_sql_file = 'sonder_units.sql'
    sonder_units_sql_to_exec = jinja2.Template(_read_file(query_path, sonder_units_sql_file)).render(city_name=city.city_name,
                                                                                                     prod_repl_db=prod_repl_db)
    units_df = DWH.query_to_df(sonder_units_sql_to_exec)
    units_df.columns = units_df.columns.str.lower()
    if len(units_df) < 1:
        print('No valid OU5 units in city')
        return None
    unit_list = tuple(units_df.unit_id.to_list())
    if len(unit_list) == 1: unit_list = '(%i)' % unit_list[0]
    # print('Units have been read, using list ', unit_list)

    # This query does 90% of the lifting
    query_file = ALERT_NAME + '.sql'
    sql_to_exec = jinja2.Template(_read_file(query_path, query_file)).render(city_name=city.city_name,
                                                                             prod_repl_db=prod_repl_db,
                                                                             rmp_db=rmp_db,
                                                                             dba_cutoff=dba_cutoff,
                                                                             sonder_units=unit_list)
    df = DWH.query_to_df(sql_to_exec)
    df.columns = df.columns.str.lower()
    df['target_date'] = pd.to_datetime(df.target_date)
    if len(df) < 1:
        print('OU5 Master query returned empty')
        return None

    # Finds booking VELOCITIES
    velocities_sql_file = 'OU5_velocities.sql'
    velocities_sql_to_exec = jinja2.Template(_read_file(query_path, velocities_sql_file)).render(prod_repl_db=prod_repl_db,
                                                                                                 rmp_db=rmp_db,
                                                                                                 dba_cutoff=dba_cutoff,
                                                                                                 sonder_units=unit_list,
                                                                                                 city_name=city.city_name)
    vel_df = DWH.query_to_df(velocities_sql_to_exec)
    vel_df.columns = vel_df.columns.str.lower()
    vel_df['target_date'] = pd.to_datetime(vel_df.target_date)
    if len(vel_df) < 1:
        print('Unable to read velocities for OU5, skipping city', city.city_name)
        return None
    # print('Velocities read')

    # Finds BOOKING CURVE
    ou5_bc_file = 'OU5_BC.sql'
    ou5_bc_sql_to_exec = jinja2.Template(_read_file(query_path, ou5_bc_file)).render(city_name=city.city_name,
                                                                                     dba_cutoff=0,
                                                                                     rmp_db=rmp_db)
    bc_df = DWH.query_to_df(ou5_bc_sql_to_exec)
    bc_df.columns = bc_df.columns.str.lower()
    bc_df['target_date'] = pd.to_datetime(bc_df.target_date)
    if len(bc_df) < 1:
        print('Unable to read booking curve for OU5, skipping', city.city_name)
        return None
    # print('BC read')

    vel_df.set_index(['target_date', 'building_ref_adj', 'br_count', 'dba'], drop=True, inplace=True)
    df = df.join(vel_df, on=['target_date', 'building_ref_adj', 'br_count', 'dba'])

    bc_df.set_index(['target_date', 'br_count'], drop=True, inplace=True)
    df = df.join(bc_df, on=['target_date', 'br_count', ])
    # print(df.head(10))

    df['adr_sdr_to_abb'] = df.sonder_unbooked_adr / df.adr_comps_unbooked
    df['or_sdr_to_abb'] = df.sonder_or / df.or_comps
    df['ou5_dba_bin'] = ''
    df['adr_S_ratio_to_ave'] = np.nan
    df['or_S_ratio_to_ave'] = np.nan
    df['adr_M_ratio_to_ave'] = np.nan
    df['or_M_ratio_to_ave'] = np.nan

    for i in np.arange(7, 399, 7):
        window_idxs = (df.dba > i) & (df.dba <= i + 7)
        tdf = df[window_idxs]
        if len(tdf) < 1: continue
        df.loc[window_idxs, 'ou5_dba_bin'] = '{minD} to {maxD}'.format(
            minD=pd.to_datetime(min(tdf.target_date)).strftime('%Y-%m-%d'),
            maxD=pd.to_datetime(max(tdf.target_date)).strftime('%Y-%m-%d'),
        )
        try:
            gdf = tdf.groupby(['building_ref_adj', 'br_count'])
            gdf = gdf.mean().reset_index()
        except:
            print('Failed to group window %i:\n' % i, tdf)
            # Some segment failed to have build_id+neighb+br_count. Data read error?
            continue

        # This group of loops is slow, but I think not worth trying to improve. Profile if/when needed
        for jdba in range(i, i + 7):
            # For dba relevant to gdf, compute adr/gdf.adr at each dba, for relevant segment
            for gseg in gdf.building_ref_adj.unique():
                for gbr_count in gdf.br_count.unique():
                    relevants_df = (df.dba == jdba) & (df.building_ref_adj == gseg) & (df.br_count == gbr_count)
                    relevants_gdf = (gdf.building_ref_adj == gseg) & (gdf.br_count == gbr_count)
                    if ~(np.sum(relevants_gdf) > 0) | ~(np.sum(relevants_df) > 0): continue

                    gdf_aveADR_S = gdf.loc[relevants_gdf, 'sonder_unbooked_adr'].to_numpy()
                    gdf_aveOR_S = gdf.loc[relevants_gdf, 'sonder_or'].to_numpy()
                    df.loc[relevants_df, 'adr_S_ratio_to_ave'] = \
                        df.loc[relevants_df, 'sonder_unbooked_adr'] / gdf_aveADR_S
                    df.loc[relevants_df, 'or_S_ratio_to_ave'] = \
                        df.loc[relevants_df, 'sonder_or'] / gdf_aveOR_S

                    gdf_aveADR_M = gdf.loc[relevants_gdf, 'adr_comps_unbooked'].to_numpy()
                    gdf_aveOR_M = gdf.loc[relevants_gdf, 'or_comps'].to_numpy()
                    df.loc[relevants_df, 'adr_M_ratio_to_ave'] = \
                        df.loc[relevants_df, 'adr_comps_unbooked'] / gdf_aveADR_M
                    df.loc[relevants_df, 'or_M_ratio_to_ave'] = \
                        df.loc[relevants_df, 'or_comps'] / gdf_aveOR_M

    df['adr_ratio_to_ave'] = df.adr_S_ratio_to_ave / df.adr_M_ratio_to_ave
    df['or_ratio_to_ave'] = df.or_S_ratio_to_ave / df.or_M_ratio_to_ave
    df['delta_to_bc'] = df.sonder_or - df.bc_target

    # drop nans (airbnb has many missing values)
    df = df.replace([np.inf, -np.inf], np.nan)
    df.dropna(inplace=True)
    df = df[(df.or_comps > 0.000001) & (df.sonder_or < 0.99999)]
    # print('After dropping nans, df is size', len(df))
    if (len(df) < 1): return df

    df['or_by_adr_final'] = df.or_ratio_to_ave / df.adr_ratio_to_ave
    df['t3_pickup'] = df.occupancy_rate_t_0 - df.occupancy_rate_t_3

    # if ((+ and -) or (- and +)): alert
    adr_positive = (df.adr_ratio_to_ave >= 1)
    adr_negative = (df.adr_ratio_to_ave < 1)
    or_positive = (df.or_ratio_to_ave >= 1)
    or_negative = (df.or_ratio_to_ave < 1)
    df = df[(adr_positive & or_negative) | (adr_negative & or_positive)]
    # print('After up_down, we have', len(df))

    # Exempts if we are near BC
    print('\t\tBefore BC_exempts', len(df))
    BC_exempts = abs(df.delta_to_bc) < 0.05
    df = df[~BC_exempts]

    # If we are below the booking curve at DBA<30 and prices are low, but there is no pickup, do not alert
    BC_exempts = (df.dba < 30) & (df.delta_to_bc < 0) & (df.adr_ratio_to_ave < 1) & (df.t3_pickup < 1)
    df = df[~BC_exempts]

    # exempts for low adr that is below booking curve
    BC_exempts = (df.adr_ratio_to_ave < 1) & (df.sonder_or / df.bc_target <= 0.95)
    df = df[~BC_exempts]

    # exempts for high adr that is above booking curve
    # IF we are over the booking curve, then ignore high ADR and ignore low OR.
    BC_exempts = ((df.or_ratio_to_ave < 1) | (df.adr_ratio_to_ave > 1)) & (df.sonder_or / df.bc_target >= 1.10)
    df = df[~BC_exempts]
    print('\t\tAfter BC_exempts\n', len(df))

    # Changed here to drop suggestions based on OR
    dominant_adr = ((df.adr_ratio_to_ave > 1.3) | (df.adr_ratio_to_ave < 0.77))
    df = df[dominant_adr]
    df['price_suggestion'] = df.sonder_unbooked_adr / df.adr_ratio_to_ave
    #   df.loc[~dominant_adr & or_positive, 'price_suggestion'] = 1.10 * df.sonder_unbooked_adr
    #   df.loc[~dominant_adr & or_negative, 'price_suggestion'] = 0.90 * df.sonder_unbooked_adr
    print('\t\tAfter dominant adr\n', len(df))
    df['Price_Multiplier'] = df.price_suggestion / df.sonder_unbooked_adr
    df['suggestion'] = \
        df['Price_Multiplier'].copy().apply(lambda x: 'x%0.2f matches ADR ratio' % (x))
    #   df.loc[~dominant_adr & or_positive, 'suggestion'] = \
    #       df.loc[~dominant_adr & or_positive, 'Price_Multiplier'].copy().apply(lambda x: 'x%0.2f to slow OR'%(x))
    #   df.loc[~dominant_adr & or_negative, 'suggestion'] = \
    #       df.loc[~dominant_adr & or_negative, 'Price_Multiplier'].copy().apply(lambda x: 'x%0.2f to raise OR'%(x))
    df['severity_score'] = df.or_by_adr_final.copy().apply(lambda x: max(x, (1 / x if x > 0 else 2)))
    # $$#outdf = pd.DataFrame()
    # $$#outdf['Date'] = df.target_date
    # $$#outdf['Date_Range'] = df.ou5_dba_bin
    # $$#outdf['City'] = city.city_name
    # $$#outdf['Building'] = df.building_ref_adj
    # $$#outdf['BR_Count'] = df.br_count
    # $$#outdf['Suggestion'] = df.suggestion
    # $$#outdf['Delta_to_BC'] = df.delta_to_bc
    # $$#outdf['T3_Pickup'] = df.t3_pickup
    # $$#outdf['Feeback'] = ''
    # $$##outdf['num_comps'] = df.avg_seg_comp_count
    # $$##outdf['BC_Target'] = df.bc_target
    # $$#outdf['Sonder_OR'] = df.sonder_or
    # $$#outdf['Market_OR'] = df.or_comps
    # $$#outdf['Sonder_ADR'] = df.sonder_unbooked_adr
    # $$#outdf['Market_ADR'] = df.adr_comps_unbooked
    # $$##outdf['Price_Multiplier'] =  df.price_suggestion / df.sonder_unbooked_adr
    # $$##outdf['Price_Match_Estimate'] = df.price_suggestion
    # $$#outdf['ADR_Final_Ratio'] = df.adr_ratio_to_ave
    # $$#outdf['OR_Final_Ratio'] = df.or_ratio_to_ave
    # $$#outdf['Ratio_of_Finals'] = df.or_by_adr_final
    # $$#outdf['T0_or'] = df.occupancy_rate_t_0
    # $$#outdf['T1_or'] = df.occupancy_rate_t_1
    # $$#outdf['T2_or'] = df.occupancy_rate_t_2
    # $$#outdf['T3_or'] = df.occupancy_rate_t_3
    # $$#outdf['T7_or'] = df.occupancy_rate_t_7
    # $$#outdf['T14_or'] = df.occupancy_rate_t_14
    # $$#outdf['Severity_Score'] = df.severity_score
    # $$#outdf.sort_values('Severity_Score', inplace=True, ascending=False)
    # $$##outdf = outdf[ : min(100, len(outdf)) ].copy()
    # $$#str_today = dt.date.today().strftime('%Y%m%d')
    # $$#outfile_name = './Analysis_OU5_data/%s_%s_byBuild.csv'%(str_today, city.city_name)
    # $$#outdf.to_csv( outfile_name, index=False )
    # $$#print("\t\tCity (byBuilding) has total up_down hits of %s :-: %i"%( city.city_name, len(outdf)) )

    # "trat" could be thresholds read from sql, but I'm not ready yet
    # trat = 1.
    # valid_magnitude = df.or_by_adr_final >= trat
    # valid_magnitude = valid_magnitude | ( df.or_by_adr_final <= 1./trat )
    # OU5_Alert_df = df[ valid_magnitude ]
    OU5_Alert_df = df
    # print('Alerting on\n', OU5_Alert_df)
    return OU5_Alert_df


def OU5_clean(df, city_obj):
    '''Cleans the messy DataFrame from OU5_Analyze. The column names must
    match exactly with the columns in the Snowflake Table or Snowflake
    controller will raise SQL errors when written.
    Returns the cleaned pd.DataFrame
    :param df: pd.DataFrame from OU5_Analyze
    :rtype: pd.DataFrame
    '''
    # print('Cleaning', df.columns)
    df = df.copy()

    df.rename(columns={'target_date' : 'date_affected',
                       'delta_to_bc': 'ou5_bc_delta',
                       't3_pickup': 'ou5_t3_pickup'
                       # 'units_in_building' : 'unit_count_segment',
                       # 'avg_seg_comp_count' : 'number_comparables',
                       }, inplace=True)

    df['reported_at'] = dt.datetime.date(dt.datetime.today())
    df['alert_type'] = 'OU5'
    df['alert_name'] = 'Mispricing - Airbnb'
    df['city_id'] = city_obj.city_id
    df['ym_assigned'] = city_obj.ym_assigned

    df.drop([
        'adr_comps_unbooked', 'or_comps', 'sonder_unbooked_adr', 'sonder_or',
        'adr_S_ratio_to_ave','or_S_ratio_to_ave','adr_M_ratio_to_ave','or_M_ratio_to_ave',
        'adr_sdr_to_abb', 'or_sdr_to_abb',
        'or_by_adr_final', 'unit_count',
        'severity_score', 'Price_Multiplier',
        'adr_ratio_to_ave', 'or_ratio_to_ave',
        'occupancy_rate_t_0', 'occupancy_rate_t_1', 'occupancy_rate_t_2', 'occupancy_rate_t_3',  'occupancy_rate_t_7',  'occupancy_rate_t_14',
        'bc_target',
        ], inplace=True, axis=1)
    return df


def OU5_check_duplicates(df, city_obj):
    ''' Checks for duplicate rows already in YM_ALERTS by comparing key columns
    Returns pd.DataFrame of new alerts not yet contained in YM_ALERTS
    :param df: pd.DataFrame from OU5_clean()
    :rtype: pd.DataFrame
    '''
    history_query = HISTORY_SQL.format(rmp_db, ALERT_NAME, city_obj.city_name)
    history = DWH.query_to_df(history_query)
    history.columns = history.columns.str.lower()
    history = history.loc[:, df.columns]
    history.set_index(['city'], drop=False, inplace=True)

    tdf = df.copy()
    tdf = tdf.append(history)
    tdf.date_affected = pd.to_datetime(tdf.date_affected).apply(lambda dd: dd.strftime('%Y-%m-%d'))
    tdf.reported_at = pd.to_datetime(tdf.reported_at).apply(lambda dd: dd.strftime('%Y-%m-%d'))
    tdf = tdf.drop_duplicates(keep=False, subset=['date_affected', 'building_ref_adj', 'br_count', 'reported_at'])

    df = df.loc[df.index.isin(tdf.index), :]
    if len(df) > 0:
        print(len(tdf), 'New values (head)\n', tdf.sort_values('building_ref_adj').head())
    else:
        print('No new OU5 alerts')
    return df


def OU5_write(df, city_obj):
    ''' Simple wrapper to write to Snowflake (should add S3 upload)
    :param df: 'cleaned' pd.DataFrame
    '''
    table_schema = {
        'database': rmp_db,
        'schema': 'rm_platform',
        'tablename': 'ym_alerts'
    }
    DWH.insert_from_df(df=df, schema=table_schema, if_exists='append')


def OU5_package(city_obj):
    ''' Wraps the relevant alert functions together
    :param city_obj: the city_obj data
    '''
    new_alerts = OU5_analyze(city=city_obj)
    if new_alerts is None:
        print('Nothing read from sql')
        return None
    if len(new_alerts) < 1: return None
    clean_alerts = OU5_clean(df=new_alerts, city_obj=city_obj)
    fresh_alerts = OU5_check_duplicates(df=clean_alerts, city_obj=city_obj)
    if fresh_alerts is None: return None
    OU5_write(df=fresh_alerts, city_obj=city_obj)
