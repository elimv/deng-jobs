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


for file_ in os.listdir("jobs"):
    if file_.endswith(".yml") and '#' not in file_:
        validate_yaml("jobs_rendered/" + file_)
        print("Validate file: {}".format(file_))
