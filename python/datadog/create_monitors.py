import os
import yaml
import yaml
import json
import boto3
import base64
from dengbase.aws.s3_hook import S3Hook
from collections import OrderedDict
from dengbase.datadog_hook import DatadogHook

S3_BUCKET_NAME = 'sonder-airflow-job-scheduler'
S3_PREFIX = 'ally/jobs'


class UpdateMonitor():
    def __init__(self, monitor_query):
        configs = []
        self.s3_hook = S3Hook()
        self.monitor_query = monitor_query
        self.datadog = DatadogHook()

    def is_yaml_file(self, s3_key):
        if ".yml" not in s3_key:
            print("Skipping s3_key: {}".format(s3_key))
            return False
        return True

    def main(self):
        s3_keys = self.s3_hook.list_keys(bucket_name=S3_BUCKET_NAME,
                                         prefix=S3_PREFIX)
        print("List of jobs to create: {}".format(s3_keys))
        # Search monitors
        monitor_id = self.get_current_monitor_id(self.monitor_query)

        # TODO
        # if monitor is missing:
        #    create a new one
        # END TODO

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
        jobs = parsed_job_config['jobs']
        # Only run the first config for each yaml
        job = jobs[0]
        return job

    def validate_config(self, job):
        if 'job_name' not in job:
            print("JOB NAME MISSING")
            return False

        if 'scheduler_args' not in job:
            print("Schdueler args MISSING")
            return False

        if 'email' not in job['scheduler_args']:
            print("EMAIL is MISSING")
            if 'page_on_failure' not in scheduler_args:
                print("Pager info also MISSING")
                return False
        return True

    def add_pager_duty_to_monitor(self, email_list, scheduler_args):
        if 'page_on_failure' in scheduler_args:
            alert = scheduler_args['page_on_failure']
            if alert:
                if 'pager_address' in scheduler_args:
                    pager_address = scheduler_args['pager_address'].strip()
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
        dag_id = 'ally__{}'.format(job['job_name'])
        scheduler_args = job['scheduler_args']
        email_list = scheduler_args['email']
        email_list = ['@' + email for email in email_list]
        email_list = self.add_pager_duty_to_monitor(email_list, scheduler_args)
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
        print(
            "******************************************************************************************************************************************************************************************************************"
        )
        print(response['monitors'])
        print(len(response['monitors']))
        print(
            "******************************************************************************************************************************************************************************************************************"
        )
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


# All airflow alerts follow the below query pattern
m = UpdateMonitor("title:Airflow Ally Alerts")
m.main()
