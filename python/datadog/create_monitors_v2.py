import yaml
from s3_hook import S3Hook
from collections import OrderedDict
from datadog_hook import DatadogHook

S3_BUCKET_NAME = 'sonder-airflow-job-scheduler'
S3_PREFIX = 'ally/v2_jobs'
S3_HOOK = S3Hook()
DATADOG_HOOK = DatadogHook()
ALLY_MONITOR_NAME_TEMPLATE = "v2_ally__{}"
ALLY_MONITOR_QUERY = "type: event {}"


def check_if_monitor_exists(query, monitor_name):
    query = query.format(monitor_name)
    print("Searching for query: {}".format(query))
    monitor = get_monitor(query=query)
    if len(monitor['counts']) == 0:
        print("Monitor for query: {} doesn't exist. Creating new one".format(
            query))
        return False
    else:
        print("Monitor for query: {} alreay exists. No need to create new one".
              format(query))
        return True


def create_monitor(query, monitor_name, message):
    query = query.format(monitor_name)
    response = DATADOG_HOOK.create_monitor(
        monitor_type='event alert',
        query=
        "events('priority:all {monitor_name} status:error tags:environment:prod').rollup('count').last('2d') > 0"
        .format(monitor_name=monitor_name),
        name="Ally V2 Job failed: {} ".format(monitor_name),
        message=message,
        tags=[],
        options={
            "notify_audit": False,
            "locked": False,
            "timeout_h": 0,
            "silenced": {},
            "include_tags": True,
            "no_data_timeframe": 5760,
            "new_host_delay": 300,
            "notify_no_data": False,
            "renotify_interval": 120,
            "thresholds": {}
        })
    print(response)


def create_monitors_for_ally():
    s3_keys = S3_HOOK.list_keys(bucket_name=S3_BUCKET_NAME, prefix=S3_PREFIX)
    print("List of jobs to create: {}".format(s3_keys))
    for s3_key in s3_keys:
        print("******************************")
        if is_yaml_file(s3_key) is False:
            continue

        job_config = S3_HOOK.read_key(key=s3_key, bucket_name=S3_BUCKET_NAME)
        job = parse_config(job_config)

        if validate_config(job) is False:
            continue

        monitor_name = ALLY_MONITOR_NAME_TEMPLATE.format(
            job['dag_args']['dag_name'])
        message = generate_monitor_message(job)
        monitor_exists = check_if_monitor_exists(ALLY_MONITOR_QUERY,
                                                 monitor_name)
        if not monitor_exists:
            create_monitor(ALLY_MONITOR_QUERY, monitor_name, message)
            print("Created monitor: {}".format(monitor_name))
        print("******************************")


def ordered_load(stream, Loader=yaml.Loader, object_pairs_hook=OrderedDict):
    class OrderedLoader(Loader):
        pass

    def construct_mapping(loader, node):
        loader.flatten_mapping(node)
        return object_pairs_hook(loader.construct_pairs(node))

    OrderedLoader.add_constructor(
        yaml.resolver.BaseResolver.DEFAULT_MAPPING_TAG, construct_mapping)
    return yaml.load(stream, OrderedLoader)


def parse_config(job_config):
    parsed_job_config = ordered_load(job_config, yaml.SafeLoader)
    job = parsed_job_config['dag']
    # Only run the first config for each yaml
    return job


def validate_config(job):
    if 'dag_args' not in job:
        print("DAG args missing. Skipping creating a monitor")
        return False
    else:
        if 'dag_name' not in job['dag_args']:
            print("dag_name missing. Skipping creating a monitor")
            return False

    if 'default_args' not in job:
        print("default_args MISSING")
        return False

    default_args = job['default_args']

    if 'email' not in default_args:
        print("email is missing")
        if 'page_on_failure' not in default_args:
            print("pager info is missing")
            return False
    return True


def add_pager_duty_to_monitor(email_list, default_args):
    if 'page_on_failure' in default_args:
        alert = default_args['page_on_failure']
        if alert:
            if 'pager_address' in default_args:
                pager_address = default_args['pager_address'].strip()
                pager_address = '@' + pager_address
                email_list.append(pager_address)
    return email_list


def generate_monitor_message(job):
    dag_id = ALLY_MONITOR_NAME_TEMPLATE.format(job['dag_args']['dag_name'])
    default_args = job['default_args']
    email_list = []
    if 'email' in default_args:
        email_list = default_args['email']

    email_list = ['@' + email for email in email_list]
    email_list = add_pager_duty_to_monitor(email_list, default_args)
    email_list_str = " ".join(email_list)
    new_message = '{{{{event.title}}}} {{{{event.text}}}} {}  \n'.format(
        email_list_str)
    return new_message


def is_yaml_file(s3_key):
    if ".yml" not in s3_key:
        print("Skipping s3_key: {}".format(s3_key))
        return False
    return True


def get_monitor(query):
    response = DATADOG_HOOK.search_monitor(query=query)
    if len(response['monitors']) > 1:
        raise Exception("Too many monitors with the same name")
    return response


if __name__ == '__main__':
    create_monitors_for_ally()
