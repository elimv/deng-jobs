import sys
import yaml

import os
from os.path import isfile, join


def validate_yaml(file_name):
    with open(file_name, 'r') as stream:
        try:
            yaml.safe_load(stream)
        except yaml.YAMLError as exc:
            raise exc

curdir = os.path.abspath(os.curdir)
jobs_dir = os.path.join(curdir, 'deng-jobs/jobs')
jobs_rendered_dir = os.path.join(curdir, 'deng-jobs/jobs_rendered')

for file_ in os.listdir(jobs_dir):
    if file_.endswith(".yml") and '#' not in file_:
        validate_yaml( os.path.join(jobs_rendered_dir, file_))
        print("Validate file: {}".format(file_))
