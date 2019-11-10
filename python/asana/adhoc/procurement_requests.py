import os
import datetime
from calendar import monthrange


def all_dates_in_month(month, day_stop, year=2019):
    """return all dates in a year"""
    if day_stop:
        days_max = day_stop + 1
    else:
        days_max = monthrange(year, month)[1] + 1
    for day in range(1, days_max):
        today = datetime.datetime.fromisoformat(str(year) + '-' + str(month).zfill(2) + '-' + str(day).zfill(2))
        yesterday = today - datetime.timedelta(days=1)
        yield([str(today)[:10], str(yesterday)[:10]])


def program():
    script_dir = "/Users/christiantan/PycharmProjects/deng-jobs/python/asana/"
    script = "asana_to_s3.py"
    config_file = " --config_file %s/asana_to_s3.cnf " % script_dir
    config_section = " --config_section procurement_requests "
    parameters = " --created_before {created_before} --created_after {created_after}"
    return script_dir + script + config_file + config_section + parameters


for dates in all_dates_in_month(11, 10):
    print(dates[0] + '\t' + dates[1])
    created_before = dates[0]
    created_after = dates[1]
    print(program().format(created_before=created_before, created_after=created_after))

