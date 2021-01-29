import argparse
import datetime
from configparser import ConfigParser
from dengbase.asana_api import Asana
from dengbase.aws.s3 import S3
from dengbase.util import Util

from python.utils.get_file_path import get_relative_file_path


def read_cnf_file(config_file: str, config_section: str):

    parser = ConfigParser()
    parser.read(config_file)

    return parser[config_section]


class Asanatos3:
    """Retrieve Procurement Requests tasks from Asana and load into Snowflake"""

    def __init__(
        self, config_file=None, config_section=None, created_before=None, created_after=None
    ):
        """ constructor class"""
        self.util = Util()
        self.gv = read_cnf_file(config_file=config_file, config_section=config_section)

        # calling S3 class init will call Aws class init which will retrieve temporary aws credentials and set env vars
        self.s3 = S3()
        # aws env vars are set by above s3 class instantiation
        self.aws_access_key_id = self.s3.aws_access_key_id
        self.aws_secret_access_key = self.s3.aws_secret_access_key
        self.aws_default_region = self.s3.aws_default_region

        self.today = datetime.datetime.utcnow().strftime("%Y-%m-%d")

        self.created_before = created_before
        self.created_after = created_after
        print("Processing " + self.created_after + "...")

        self.task_data_fields_to_include = eval(self.gv["task_data_fields_to_include"])
        self.project_gid = self.gv["project_gid"]
        if "section_gid" in self.gv.keys():
            self.section_gid = self.gv["section_gid"]
        else:
            self.section_gid = None
        self.s3_bucket = self.gv["s3_bucket"]
        self.min_fields_present_cnt = self.gv["min_fields_present_cnt"]
        self.required_fields = eval(self.gv["required_fields"])
        self.s3_filename = self.project_gid + "/" + self.created_after + ".json"

    ####################################################################################
    class AsanaOperations:
        """Pull Asana data to process"""

        def __init__(self, parent):
            """constructor"""
            self.parent = parent
            self.asana = Asana()

        def get_tasks(self):
            """return tasks to process"""
            condition = ""
            # print(self.parent.aws_access_key_id)
            if self.parent.created_before is not None or self.parent.created_after is not None:
                if self.parent.created_before:
                    condition = condition + "created_on.before=" + self.parent.created_before
                if self.parent.created_after:
                    condition = condition + "&created_on.after=" + self.parent.created_after
            if self.parent.section_gid:
                condition = condition + "&sections.all=%s" % self.parent.section_gid
            condition = condition + "&projects.all=%s" % self.parent.project_gid
            tasks = self.asana.tasks_search(condition)
            print(tasks)
            actionable_tasks = []
            for task in tasks["data"]:
                # print(task['gid'])
                fields = self.asana.ret_task_fields(
                    task["gid"], self.parent.task_data_fields_to_include
                )

                passed_fields_check = True
                # filter out tasks that don't have enough fields
                if len(fields) > int(self.parent.min_fields_present_cnt):

                    # filter out tasks that do not have all of the required fields
                    for field in self.parent.required_fields:
                        if field not in fields.keys():
                            passed_fields_check = False
                            break
                else:
                    passed_fields_check = False

                if passed_fields_check:
                    actionable_tasks.append(fields)

            return actionable_tasks

        def write_to_s3(self):
            """ pull tasks and write to s3"""
            tasks = self.get_tasks()
            # print(tasks)
            # escape quotes and remove '[' and ']' at beginning and end of line
            tasks = (
                str(tasks)
                .replace('"', "'")
                .replace("'", '"')
                .replace("None", '""')
                .replace('""""', '""')[1:-1]
            )
            # split each array into new lines
            tasks = tasks.replace('"},', '"},\n')
            # print(tasks)
            self.parent.s3.put_object(tasks, self.parent.s3_bucket, self.parent.s3_filename)

    ########################## M A I N #######################

    def main(self):
        """ main program """
        asana = Asanatos3.AsanaOperations(self)
        asana.write_to_s3()


class Launcher:
    """ Launch the ETL job """

    def __init__(self):
        parser = argparse.ArgumentParser(description="Procurement Requests")
        parser.add_argument(
            "--config_file",
            help="Configuration filename where configuration section can be found",
            type=str,
        )
        parser.add_argument("--config_section", help="Configuration section to execute", type=str)
        parser.add_argument(
            "--created_before", help="Pull tasks created before this date (YYYY-MM-DD)"
        )
        parser.add_argument(
            "--created_after", help="Pull tasks created after this date (YYYY-MM-DD)"
        )
        self.args = parser.parse_args()

    def launch(self):
        pr = Asanatos3(
            config_file=get_relative_file_path(
                file_path=self.args.config_file, caller_file_path=__file__
            ),
            config_section=self.args.config_section,
            created_before=self.args.created_before,
            created_after=self.args.created_after,
        )
        pr.main()


##########
## MAIN ##
##########

if __name__ == "__main__":
    run = Launcher()
    run.launch()
