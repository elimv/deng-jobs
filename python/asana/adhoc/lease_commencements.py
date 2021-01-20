import datetime
import os
from calendar import monthrange

MONTH = 10
DAY_FROM = 10
DAY_TO = 31


def all_dates_in_month(month, day_from, day_to=None, year=2019):
    """return all dates in a year"""
    if day_to:
        days_max = day_to + 1
    else:
        days_max = monthrange(year, month)[1] + 1
    for day in range(day_from, days_max):
        today = datetime.datetime.fromisoformat(
            str(year) + "-" + str(month).zfill(2) + "-" + str(day).zfill(2)
        )
        tomorrow = today + datetime.timedelta(days=1)
        yield ([str(tomorrow)[:10], str(today)[:10]])


def program():
    set_env = "export CONFIG_ENV=prod; "
    script_dir = "/Users/christiantan/PycharmProjects/deng-jobs/python/asana/"
    script = "asana_to_s3.py"
    config_file = " --config_file %s/asana_to_s3.cnf " % script_dir
    config_section = " --config_section lease_commencements "
    parameters = " --created_before {created_before} --created_after {created_after}"
    return set_env + "python " + script_dir + script + config_file + config_section + parameters


def main():
    print(os.popen("date").read())
    for dates in all_dates_in_month(MONTH, DAY_FROM, DAY_TO):
        print(str(dates[0]) + "\t" + str(dates[1]))
        created_before = dates[0]
        created_after = dates[1]
        run_me = program().format(created_before=created_before, created_after=created_after)
        print(run_me[200:])
        print(os.popen(run_me).read().strip())
        os.popen("sleep 1")
        print(os.popen("date").read())


main()
