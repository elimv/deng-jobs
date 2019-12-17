import os
import io
try:
    from urllib.request import urlopen
except ImportError:
    from urllib2 import urlopen
import json
import pandas as pd
from pandas.io.json import json_normalize
from datetime import datetime
from s3_hook import S3Hook
from postgres_hook import PostgresHook

SCHEMA_PATH = os.path.join(os.path.dirname(__file__), 'deals_change_log.json')

S3_HOOK = S3Hook()
DWH = PostgresHook(
    login=os.getenv('POSTGRES_USER'),
    password=os.getenv('POSTGRES_PASSWORD'),
    host="dragonfly-underwriting.cuvrzqaoldzk.us-east-1.rds.amazonaws.com",
    port="5432",
    schema="dragonfly_underwriting")

API_TOKEN_S3_BUCKET_NAME = 'data-config'
API_TOKEN_S3_KEY = 'api-master.json'
PIPEDRIVE_API_TOKEN_KEY = 'pipedrive_api_key'

PIPEDRIVE_URL = 'https://api.pipedrive.com/v1/'


def _read_file(dir_path, file_name):
    with open("{}/{}".format(dir_path, file_name)) as f:
        output = f.read()
    return output


def _create_target_table_if_not_exists():
    dir_path = os.path.dirname(os.path.realpath(__file__))
    schema_json = json.loads(_read_file(dir_path, SCHEMA_PATH))
    DWH.create_table(schema_json, env="", if_not_exists=True)
    return schema_json


def _get_api_token_from_s3():
    s3_key = S3_HOOK.read_key(bucket_name=API_TOKEN_S3_BUCKET_NAME,
                              key=API_TOKEN_S3_KEY)
    return json.loads(s3_key)[PIPEDRIVE_API_TOKEN_KEY]


def _get_updated_deals(last_snapshot_timestamp, api_token):
    deals = pd.DataFrame()
    start_index = 0
    has_more_pages = True
    while has_more_pages:
        deals_page = _call_pipedrive_api(
            PIPEDRIVE_URL + 'deals?status=all_not_deleted&start=' +
            str(start_index) + '&api_token=' + api_token)
        deals = deals.append(json_normalize(deals_page['data']),
                             ignore_index=True)
        has_more_pages = _response_has_more_pages(deals_page)
        start_index += 100

    for index, row in deals.iterrows():
        if datetime.strptime(row['update_time'],
                             '%Y-%m-%d %H:%M:%S') < last_snapshot_timestamp:
            deals.drop(index, inplace=True)
    return deals


def _get_raw_deals_change_logs(deals, api_token):
    deals_change_logs = pd.DataFrame()
    for index, row in deals.iterrows():
        start_index = 0
        has_more_pages = True
        while has_more_pages:
            deals_change_logs_page = _call_pipedrive_api(PIPEDRIVE_URL +
                                                         'deals/' +
                                                         str(row['id']) +
                                                         '/flow?&start=' +
                                                         str(start_index) +
                                                         '&api_token=' +
                                                         api_token)
            deals_change_logs = deals_change_logs.append(json_normalize(
                deals_change_logs_page['data']),
                                                         ignore_index=True)
            has_more_pages = _response_has_more_pages(deals_change_logs_page)
            start_index += 100
    return deals_change_logs


def _response_has_more_pages(response):
    return response['additional_data']['pagination'][
        'more_items_in_collection']


def _call_pipedrive_api(url):
    return json.loads(urlopen(url).read())


def _build_deals_change_logs_df(raw_deals_change_logs, last_snapshot_timestamp,
                                snapshot_timestamp):
    deals_change_logs = pd.DataFrame()
    for index, row in raw_deals_change_logs.iterrows():
        timestamp = datetime.strptime(row['timestamp'], '%Y-%m-%d %H:%M:%S')
        if last_snapshot_timestamp < timestamp <= snapshot_timestamp and row[
                'object'] == 'dealChange':
            field_changed = row['data.field_key']
            if field_changed == 'stage_id' or field_changed == 'status' or field_changed == 'add_time':
                change_log_entry = _build_change_log_entry(
                    row, field_changed, snapshot_timestamp)
                deals_change_logs = deals_change_logs.append(change_log_entry,
                                                             ignore_index=True)
    return deals_change_logs


def _build_change_log_entry(raw_change_log_entry, field_changed,
                            snapshot_timestamp):
    change_log_entry = {
        'id': int(raw_change_log_entry['data.id']),
        'field_changed': field_changed,
        'deal_id': int(raw_change_log_entry['data.item_id']),
        'user_id': int(raw_change_log_entry['data.user_id']),
        'timestamp': raw_change_log_entry['timestamp'],
        'snapshot_date': snapshot_timestamp.date(),
        'snapshot_at': snapshot_timestamp.strftime("%Y-%m-%d %H:%M:%S")
    }
    if field_changed == 'stage_id' or field_changed == 'status':
        change_log_entry.update({
            'old_value':
            raw_change_log_entry['data.old_value'],
            'new_value':
            raw_change_log_entry['data.new_value']
        })
    elif field_changed == 'add_time':
        change_log_entry.update({
            'field_changed': 'status',
            'old_value': None,
            'new_value': 'new'
        })
    return change_log_entry


def _prepare_df_for_write(df, table_name, table_namespace):
    target_columns = self.get_table_schema(table=table_name,
                                           namespace=table_namespace).columns
    # Ensure we have all of the right columns
    for col in target_columns:
        if col[0] not in df.columns:
            raise ValueError("Dataframe missing column %s", col[0])
    # Ensure column ordering is appropriate
    df = df.loc[:, [col[0] for col in target_columns]]
    return df


def main():
    api_token = _get_api_token_from_s3()
    snapshot_time = datetime.utcnow()
    schema = _create_target_table_if_not_exists()

    last_snapshot_timestamp = DWH.query_to_df(
        "select MAX(snapshot_at) from " + schema['database'] + "." +
        schema['schema'] + "." + schema['tablename']).iloc[0]['max']
    if last_snapshot_timestamp is None:
        last_snapshot_timestamp = datetime.min

    deals = _get_updated_deals(last_snapshot_timestamp, api_token)
    print("Loaded %s deal to record change logs", len(deals))

    raw_deals_change_logs = _get_raw_deals_change_logs(deals, api_token)
    deals_change_logs = _build_deals_change_logs_df(raw_deals_change_logs,
                                                    last_snapshot_timestamp,
                                                    snapshot_time)
    print("Loaded %s deal change logs", len(deals_change_logs))
    print(deals_change_logs)

    dir_path = os.path.dirname(os.path.realpath(__file__))
    schema_json = json.loads(_read_file(dir_path, SCHEMA_PATH))

    if len(deals_change_logs) > 0:
        df_to_table(deals_change_logs, schema_json)
        print("Wrote %s deal change logs", len(deals_change_logs))


if __name__ == '__main__':
    main()
