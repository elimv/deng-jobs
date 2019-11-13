import yaml
from s3_hook import S3Hook
from datadog import initialize, api
import yaml
import json
import boto3
import base64
import os
from collections import OrderedDict


def ordered_load(stream, Loader=yaml.Loader, object_pairs_hook=OrderedDict):
    class OrderedLoader(Loader):
        pass

    def construct_mapping(loader, node):
        loader.flatten_mapping(node)
        return object_pairs_hook(loader.construct_pairs(node))

    OrderedLoader.add_constructor(
        yaml.resolver.BaseResolver.DEFAULT_MAPPING_TAG, construct_mapping)
    return yaml.load(stream, OrderedLoader)


configs = []
new_message = ""

S3_BUCKET_NAME = 'sonder-airflow-job-scheduler'

s3_hook = S3Hook(aws_access_key_id=os.environ.get('AWS_ACCESS_KEY_ID'),
                 aws_secret_access_key=os.environ.get('AWS_SECRET_ACCESS_KEY'),
                 aws_session_token=os.environ.get('AWS_SESSION_TOKEN'))
s3_keys = s3_hook.list_keys(bucket_name=S3_BUCKET_NAME, prefix="ally/jobs")
print("List of jobs to create: {}".format(s3_keys))

for s3_key in s3_keys:
    if ".yml" not in s3_key:
        print("Skipping s3_key: {}".format(s3_key))
        continue
    job_config = s3_hook.read_key(key=s3_key, bucket_name=S3_BUCKET_NAME)
    parsed_job_config = ordered_load(job_config, yaml.SafeLoader)
    tasks = parsed_job_config['tasks']
    jobs = parsed_job_config['jobs']
    print(job_config)
    parsed_job_config = ordered_load(job_config, yaml.SafeLoader)
    job = parsed_job_config['jobs'][0]
    dag_id = 'ally__{}'.format(job['job_name'])
    email_list = job['scheduler_args']['email']
    email_list = ['@' + email for email in email_list]
    if 'page_on_failure' in job['scheduler_args']:
        alert = job['scheduler_args']['page_on_failure']
        if alert:
            if 'pager_address' in job['scheduler_args']:
                pager_address = job['scheduler_args']['pager_address'].strip()
                pager_address = '@' + pager_address
                email_list.append(pager_address)
    email_list_str = " ".join(email_list)
    new_message = new_message + '{{{{#is_match "event.title" "{}"}}}} {{{{event.title}}}} {{{{event.text}}}}   {} {{{{/is_match}}}} \n'.format(
        "airflow.jobs." + dag_id, email_list_str)

options = {
    'api_key': '4cc7fe513be085bb7712033b71531c2c',
    'application_key': '392095c6c9e52f4b38a1645ad7030dda8ba856b7'
}

initialize(**options)

# Search monitors
response = api.Monitor.search(query="title:Airflow Ally Alerts")
if len(response['monitors']) > 1:
    raise Exception("Too many monitors with the same name")

if len(response['monitors']) == 0:
    raise Exception("Too few monitors")

id = response['monitors'][0]['id']

response = api.Monitor.get(id, group_states='all')
message = response['message']

print("CURRENT MESSATGE")
print(message)

print("NEW MESSAGE")
print(new_message)

retry = 0
if new_message != message:
    response = api.Monitor.update(id, message=new_message)
    updated_message = api.Monitor.get(id, group_states='all')['message']

    if updated_message.strip() != new_message.strip():
        while (updated_message.strip() != new_message.strip() and retry < 3):
            retry = retry + 1
            print("Retrying. Retry count: {}".format(retry))
            response = api.Monitor.update(id, message=new_message)
            updated_message = api.Monitor.get(id,
                                              group_states='all')['message']
            print(updated_message.strip())
            print(new_message.strip())
            print("raise error")
        if updated_message.strip() != new_message.strip():
            print("monitor was unable to be updated")

    print("successfully updated on the retry: {}".format(retry))
    print(response)
