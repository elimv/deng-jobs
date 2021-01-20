import argparse
import datetime
import os
import sys
from dengbase.asana_api import Asana
from dengbase.aws.s3 import S3
from dengbase.base import Base
from dengbase.google_api import Drive
from dengbase.pgdb import Pgdb
from dengbase.sonder_snowflake import SonderSnowflake
from dengbase.util import Util


class DBtoGdrive:
    """Run Crawler on s3 and load data into Snowflake"""

    ASANA_PROJ_GID = "1138912359245521"
    ASANA_TASKS_EXCLUDE = ["1138912359245523", "1138912359245550", "1138912359245525"]

    def __init__(self, config_file=None, config_section=None):
        """ constructor class"""
        self.util = Util()
        self.base = Base(config_section=config_section, config_file=config_file)
        self.gv = self.base.config
        self.aws_access_key_id = os.environ["AWS_ACCESS_KEY_ID"]
        self.aws_secret_access_key = os.environ["AWS_SECRET_ACCESS_KEY"]
        self.aws_default_region = os.environ["AWS_DEFAULT_REGION"]

        self.s3 = S3(
            aws_access_key_id=self.aws_access_key_id,
            aws_secret_access_key=self.aws_secret_access_key,
            aws_default_region=self.aws_default_region,
        )

        self.today = datetime.datetime.utcnow().strftime("%Y-%m-%d")
        self.out_file = (
            self.util.tmp_dir
            + "/{{REQUEST}}_%s.csv" % datetime.datetime.now().strftime("%Y_%m_%d_%I_%M_%S")
        )

    ####################################################################################
    class AsanaOperations:
        """Pull Asana data to process"""

        def __init__(self, parent):
            """constructor"""
            self.parent = parent
            self.asana = Asana()
            self.approved_comment = "#approved"

        def is_approved(self, task_gid):
            """return True if task has comment of approved from a blessed approver"""
            comments = self.asana.ret_comments(task_gid)
            for comment in comments:
                if self.approved_comment in comment["text"]:
                    if comment["created_by"] in self.parent.gv["approvers"]:
                        return True
            return False

        def get_tasks(self):
            """return tasks to process"""
            curr_datetime = datetime.datetime.utcnow()
            tasks = self.asana.tasks_search(
                "completed=false&projects.all=%s" % DBtoGdrive.ASANA_PROJ_GID
            )
            actionable_tasks = []
            for task in tasks["data"]:
                if task["gid"] in DBtoGdrive.ASANA_TASKS_EXCLUDE:
                    continue

                # print(task['gid'])
                fields = self.asana.ret_task_fields(task["gid"])
                print(fields)

                ### check 0: cron schedule
                cron_schedule = fields["cron schedule (optional)"]
                if cron_schedule:
                    if not self.parent.util.chk_execute_now(cron_schedule, curr_datetime):
                        print(cron_schedule + "\tschedule is not yet executable.")
                        continue

                ### check 1: approved by a blessed approver
                if not self.is_approved(task["gid"]):
                    print(task["gid"] + " is not yet approved.")
                    continue

                ### All checks passed. Good to execute.
                actionable_tasks.append(fields)

            return actionable_tasks

    ####################################################################################
    class DBOperations:
        """Inner class that takes care of DB sql operations"""

        def __init__(self, parent, task):
            """constructor"""
            self.parent = parent
            # print(task['data source'])
            if task["data source"] == "snowflake":
                self.db = SonderSnowflake(database=task["database"])
            else:
                self.db = Pgdb(dbid=task["data source"], dbname=task["database"])

        def execute_request(self, task):
            """ execute query against DB """
            self.parent.out_file = self.parent.out_file.replace("{{REQUEST}}", task["gid"])
            self.db.output_to_csv(task["query"], self.parent.out_file)
            gapi = Drive()
            print(task["google shared drive"], task["google folder"])
            gapi.upload_to_gdrive_folder(
                upload_file=self.parent.out_file,
                sub_folder_name=None,
                description="Asana: " + task["gid"],
                team_drive=task["google shared drive"],
                folder=task["google folder"],
            )
            del gapi

    ########################## M A I N #######################

    def main(self):
        """ main program """

        asana = DBtoGdrive.AsanaOperations(self)
        tasks = asana.get_tasks()
        print(tasks)
        for task in tasks:
            print(task)
            task["database"] = self.util.ret_cleansed_name(task["database"])
            task["data source"] = self.util.ret_cleansed_name(task["data source"])

            if not task["cron schedule (optional)"]:
                # no value in cron schedule means it's a one time load
                one_time_run = True
            else:
                one_time_run = False

            db = self.DBOperations(self, task)
            db.execute_request(task)

            if one_time_run:
                # close task since it's a one time load so we don't pick it up again
                asana.asana.complete_task(task["gid"])


class Launcher:
    """ Launch the ETL job """

    def __init__(self):
        parser = argparse.ArgumentParser(description="S3 to Snowflake")
        parser.add_argument(
            "--config_file",
            help="Configuration filename where configuration section can be found",
            type=str,
        )
        parser.add_argument("--config_section", help="Configuration section to execute", type=str)
        self.args = parser.parse_args()

    def launch(self):
        db2gd = DBtoGdrive(self.args.config_file, self.args.config_section)
        db2gd.main()


##########
## MAIN ##
##########

if __name__ == "__main__":
    run = Launcher()
    run.launch()
