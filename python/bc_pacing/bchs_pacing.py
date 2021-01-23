import datetime as dt
import pandas as pd
from dengbase.util import Util

from python.utils.get_file_path import get_relative_file_path

LOG = Util.get_logger(__name__)

todays_date_no_tz = pd.to_datetime(
    pd.to_datetime("now").tz_localize("UTC").tz_convert("America/Los_Angeles").strftime("%Y-%m-%d")
) + pd.Timedelta(13, "h")
todays_date_no_tz = todays_date_no_tz.strftime("%Y-%m-%d")


def create_table(dwh_hook):
    with open("./create_table.sql") as f:
        create_table = f.read()
    dwh_hook.execute(create_table)
    LOG.info("creating table".format(table))


def pacing_analyze(rm_platform_hook):
    file_path = "./Pacing_HS_by_DBA.sql"
    file_path = get_relative_file_path(file_path=file_path, caller_file_path=__file__)

    with open(file_path) as f:
        query = f.read()
        df = rm_platform_hook.query_to_df(query)
        df.columns = map(str.lower, df.columns)
        df["target_date"] = pd.to_datetime(df.target_date)
        df["building_id"] = df.loc[:, "building_id"].astype(int)

        if len(df) < 1:
            print("query is empty")
            return None

    if len(df) > 0:
        pass
    else:
        print("No results")
        return None

    return df


def pacing_clean(df):
    df = df.copy()
    df.rename(columns={"building_ref_adj": "building"}, inplace=True)
    df["snapshot_date"] = dt.datetime.now()
    return df


def write(df, eng):
    table_schema = {"database": "dwh", "schema": "dashboards", "tablename": "bc_pacing_by_dba"}
    eng.insert_from_df(df, table_schema, if_exists="append")


def package(dwh_hook, rm_platform_hook):
    new_rows = pacing_analyze(rm_platform_hook)
    if new_rows is None:
        return None
    clean_rows = pacing_clean(new_rows)
    write(clean_rows, dwh_hook)
