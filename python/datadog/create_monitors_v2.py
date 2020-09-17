import yaml
from dengbase.aws.s3_hook import S3Hook
from collections import OrderedDict
from dengbase.datadog_hook import DatadogHook

S3_BUCKET_NAME = 'sonder-airflow-job-scheduler'
S3_PREFIX = 'ally/v2_jobs'
S3_HOOK = S3Hook()
DATADOG_HOOK = DatadogHook()
ALLY_MONITOR_NAME_TEMPLATE = "ally_{}"
ALLY_MONITOR_QUERY = "type: metric {}"


def check_if_monitor_exists(query, monitor_name):
    query = query.format(monitor_name)
    print("Searching for query: {}".format(query))
    monitor = get_monitor(query=query)

    if len(monitor['monitors']) > 1:
        monitor_names = set()
        # Making sure monitor names are same
        for current_monitor in monitor['monitors']:
            monitor_names.add(current_monitor['name'])

        if len(monitor['monitors']) != len(monitor_names):
            raise Exception("Too many monitors with the same name")

    if len(monitor['counts']) == 0:
        print("Monitor for query: {} doesn't exist. Creating new one".format(
            query))
        return None
    else:
        print("Monitor for query: {} alreay exists. No need to create new one".
              format(query))
        return monitor['monitors'][0]['id']


def create_monitor(query, monitor_name, message):
    query = query.format(monitor_name)
    print("*****************************")
    print("avg(last_5m):avg:ally.jobs.{monitor_name}{{*}} > 0".format(
        monitor_name=monitor_name))
    print(monitor_name)
    print("*****************************")
    response = DATADOG_HOOK.create_monitor(
        monitor_type='metric alert',
        query="avg(last_5m):avg:ally.jobs.{monitor_name}{{*}} > 0".format(
            monitor_name=monitor_name),
        name="Ally Job failed: {} ".format(monitor_name),
        message=message,
        tags=[],
        options={
            "notify_audit": False,
            "locked": False,
            "timeout_h": 0,
            "new_host_delay": 300,
            "require_full_window": False,
            "notify_no_data": False,
            "renotify_interval": 1440,
            "escalation_message": "",
            "no_data_timeframe": None,
            "include_tags": True,
            "thresholds": {
                "critical": 0
            }
        })
    print(response)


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


def update_message(monitor_id, message, new_message):
    retry = 0
    response = DATADOG_HOOK.update_monitor(monitor_id, message=new_message)
    updated_message = DATADOG_HOOK.get_monitor(monitor_id,
                                               group_states='all')['message']
    if updated_message is None:
        updated_message = ""

    # For some reason, monitor was not updating on first go.
    # Retrying made it work. Could just be lag between the update
    # but didn't get the chance to look further into this
    if updated_message.strip() != new_message.strip():
        while (updated_message.strip() != new_message.strip() and retry < 3):
            retry = retry + 1
            print("Retrying. Retry count: {}".format(retry))
            #response = api.Monitor.update(monitor_id, message=new_message)
            response = DATADOG_HOOK_monitor.update_monitor(
                monitor_id=monitor_id, message=new_message)
            #updated_message = api.Monitor.get(
            #monitor_id, group_states='all')['message']
            updated_message = DATADOG_HOOK_monitor.get_monitor(
                monitor_id)['message']
        if updated_message.strip() != new_message.strip():
            raise Exception("monitor was unable to be updated")
    return response


def generate_monitor_message(job):
    dag_id = ALLY_MONITOR_NAME_TEMPLATE.format(job['dag_args']['dag_name'])
    default_args = job['default_args']
    email_list = []
    if 'email' in default_args:
        email_list = default_args['email']

    email_list = ['@' + email for email in email_list]
    email_list = add_pager_duty_to_monitor(email_list, default_args)
    email_list_str = " ".join(email_list)
    new_message = '{}'.format(email_list_str)
    return new_message


def is_yaml_file(s3_key):
    if ".yml" not in s3_key:
        print("Skipping s3_key: {}".format(s3_key))
        return False
    return True


def get_current_monitor_message(monitor_id):
    response = DATADOG_HOOK.get_monitor(monitor_id, group_states='all')
    message = response['message']
    return message


def get_monitor(query):
    response = DATADOG_HOOK.search_monitor(query=query)
    return response


def delete_orphan_monitors(valid_datadog_monitors):
    monitors = get_monitor("type: metric Ally Job failed")
    actual_datadog_monitors = []
    for monitor in monitors['monitors']:
        monitor_name = monitor['name']
        monitor_id = monitor['id']
        monitor_name = monitor_name.split(":")[1].strip()
        actual_datadog_monitors.append(monitor_name.strip())
        if monitor_name not in valid_datadog_monitors:
            print(
                "Uh oh ! monitor name: {} monitor id: {} is not present in any of the Ally YAMLs. Deleting it."
                .format(monitor_name, monitor_id))
            DATADOG_HOOK.delete_monitor(monitor_id)
        else:
            print("Monitor: {} is present".format(monitor_name))


def delete_all():
    monitors = get_monitor("Ally Job failed")
    print(monitors)
    actual_datadog_monitors = []
    print(len(monitors['monitors']))
    for monitor in monitors['monitors']:
        monitor_name = monitor['name']
        monitor_id = monitor['id']
        monitor_name = monitor_name.split(":")[1].strip()
        DATADOG_HOOK.delete_monitor(monitor_id)
        print("Deleted monitor_name: {} monitor_id: {}".format(
            monitor_name, monitor_id))


def create_monitors_for_ally():
    s3_keys = S3_HOOK.list_keys(bucket_name=S3_BUCKET_NAME, prefix=S3_PREFIX)
    print("List of monitors to create: {}".format(s3_keys))
    valid_datadog_monitors = []
    for s3_key in s3_keys:
        if is_yaml_file(s3_key) is False:
            continue

        job_config = S3_HOOK.read_key(key=s3_key, bucket_name=S3_BUCKET_NAME)
        job = parse_config(job_config)

        if validate_config(job) is False:
            continue

        monitor_name = ALLY_MONITOR_NAME_TEMPLATE.format(
            job['dag_args']['dag_name'])
        new_message = generate_monitor_message(job)
        monitor_id = check_if_monitor_exists(ALLY_MONITOR_QUERY, monitor_name)
        valid_datadog_monitors.append(monitor_name)

        if monitor_id is None:
            create_monitor(ALLY_MONITOR_QUERY, monitor_name, new_message)
            print("Created monitor: {}".format(monitor_name))

        else:
            # check and update if the monitor message has changed
            current_message = get_current_monitor_message(monitor_id)
            current_message = current_message.strip()
            if current_message != new_message:
                response = update_message(monitor_id, current_message,
                                          new_message)
                print("successfully updated monitor")
            else:
                print("Monitor message didn't change. No need to update")
    return valid_datadog_monitors


def main():
    valid_datadog_monitors = create_monitors_for_ally()
    delete_orphan_monitors(valid_datadog_monitors)


if __name__ == '__main__':
    main()
