import os
import yaml
import yaml
import json
import boto3
import base64
from s3_hook import S3Hook
from collections import OrderedDict
from datadog_hook import DatadogHook

S3_BUCKET_NAME = 'sonder-airflow-job-scheduler'
S3_PREFIX = 'ally/v2_jobs'


class UpdateMonitor():
    def __init__(self, monitor_query):
        configs = []
        self.s3_hook = S3Hook()
        self.datadog = DatadogHook()
        self.monitor_query = monitor_query
        self.ally_monitor_tile = "Ally V2 Alerts"
        self.ally_monitor_query = "type: event {}".format(
            self.ally_monitor_tile)

    def create_ally_monitor_if_not_exists(self, query):
        monitor = self.get_monitor(query=self.ally_monitor_query)
        if len(monitor['counts']) == 0:
            print(
                "Monitor for query: {} doesn't exist. Creating new one".format(
                    query))
            response = self.datadog.create_monitor(
                monitor_type='event alert',
                query=
                "events('priority:all airflow.jobs.* status:error tags:environment:test').rollup('count').last('2d') > 0",
                name=self.ally_monitor_tile,
                message=
                "Creating new monitor programmatically. It will populated soon",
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
                    "renotify_interval": 0,
                    "thresholds": {}
                })
            print(response)
        else:
            print(
                "Monitor for query: {} already exists. Don't need to create a new one"
                .format(query))

    def run(self):
        self.create_ally_monitor_if_not_exists(self.monitor_query)
        s3_keys = self.s3_hook.list_keys(bucket_name=S3_BUCKET_NAME,
                                         prefix=S3_PREFIX)
        print("List of jobs to create: {}".format(s3_keys))

        monitor_id = self.get_current_monitor_id(self.ally_monitor_query)
        message = self.get_current_monitor_message(monitor_id)
        new_message = self.parse_config_and_generate_monitor_message(s3_keys)
        if new_message != message:
            response = self.update_message(monitor_id, message, new_message)
            print(new_message)
            print("successfully updated monitor")
        else:
            print("Monitor message didn't change. No need to update")

    def ordered_load(self,
                     stream,
                     Loader=yaml.Loader,
                     object_pairs_hook=OrderedDict):
        class OrderedLoader(Loader):
            pass

        def construct_mapping(loader, node):
            loader.flatten_mapping(node)
            return object_pairs_hook(loader.construct_pairs(node))

        OrderedLoader.add_constructor(
            yaml.resolver.BaseResolver.DEFAULT_MAPPING_TAG, construct_mapping)
        return yaml.load(stream, OrderedLoader)

    def parse_config(self, job_config):
        parsed_job_config = self.ordered_load(job_config, yaml.SafeLoader)
        job = parsed_job_config['dag']
        # Only run the first config for each yaml
        return job

    def validate_config(self, job):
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

        if 'email' not in job['default_args']:
            print("email is missing")
            if 'page_on_failure' not in default_args:
                print("pager info is missing")
                return False
        return True

    def add_pager_duty_to_monitor(self, email_list, default_args):
        if 'page_on_failure' in default_args:
            alert = default_args['page_on_failure']
            if alert:
                if 'pager_address' in default_args:
                    pager_address = default_args['pager_address'].strip()
                    pager_address = '@' + pager_address
                    email_list.append(pager_address)
        return email_list

    def parse_config_and_generate_monitor_message(self, s3_keys):
        new_message = ""
        for s3_key in s3_keys:
            if self.is_yaml_file(s3_key) is False:
                continue
            job_config = self.s3_hook.read_key(key=s3_key,
                                               bucket_name=S3_BUCKET_NAME)
            job = self.parse_config(job_config)
            if self.validate_config(job) is False:
                continue
            new_message = new_message + self.generate_monitor_message(job)
        return new_message

    def generate_monitor_message(self, job):
        dag_id = 'ally_v2__{}'.format(job['dag_args']['dag_name'])
        default_args = job['default_args']
        email_list = default_args['email']
        email_list = ['@' + email for email in email_list]
        email_list = self.add_pager_duty_to_monitor(email_list, default_args)
        email_list_str = " ".join(email_list)
        new_message = '{{{{#is_match "event.title" "{}"}}}} {{{{event.title}}}} {{{{event.text}}}}   {} {{{{/is_match}}}} \n'.format(
            "airflow.jobs." + dag_id, email_list_str)
        return new_message

    def get_current_monitor_message(self, monitor_id):
        response = self.datadog.get_monitor(monitor_id, group_states='all')
        message = response['message']
        return message

    def get_current_monitor_id(self, query):
        response = self.datadog.search_monitor(query=query)
        if len(response['monitors']) > 1:
            raise Exception("Too many monitors with the same name")

        if len(response['monitors']) == 0:
            raise Exception("Monitor currently missing")

        monitor_id = response['monitors'][0]['id']
        return monitor_id

    def update_message(self, monitor_id, message, new_message):
        retry = 0
        response = self.datadog.update_monitor(monitor_id, message=new_message)
        updated_message = self.datadog.get_monitor(
            monitor_id, group_states='all')['message']
        if updated_message is None:
            updated_message = ""

        # For some reason, monitor was not updating on first go.
        # Retrying made it work. Could just be lag between the update
        # but didn't get the chance to look further into this
        if updated_message.strip() != new_message.strip():
            while (updated_message.strip() != new_message.strip()
                   and retry < 3):
                retry = retry + 1
                print("Retrying. Retry count: {}".format(retry))
                #response = api.Monitor.update(monitor_id, message=new_message)
                response = self.datadog_monitor.update_monitor(
                    monitor_id=monitor_id, message=new_message)
                #updated_message = api.Monitor.get(
                #monitor_id, group_states='all')['message']
                updated_message = self.datadog_monitor.get_monitor(
                    monitor_id)['message']
            if updated_message.strip() != new_message.strip():
                raise Exception("monitor was unable to be updated")
        return response

    def is_yaml_file(self, s3_key):
        if ".yml" not in s3_key:
            print("Skipping s3_key: {}".format(s3_key))
            return False
        return True

    def get_monitor(self, query):
        response = self.datadog.search_monitor(query=query)
        print(query)
        print(response['monitors'])
        print(len(response['monitors']))
        if len(response['monitors']) > 1:
            raise Exception("Too many monitors with the same name")
        return response


# All airflow alerts follow the below query pattern
m = UpdateMonitor()
m.run()
