import argparse, datetime
from base import Base
from util import Util
from s3 import S3
from asana_api import Asana


class Asanatos3:
    """Retrieve Procurement Requests tasks from Asana and load into Snowflake"""

    def __init__(self, config_file=None, config_section=None, created_before=None, created_after=None):
        """ constructor class"""
        self.util = Util()
        self.base = Base(config_section=config_section, config_file=config_file)
        self.gv = self.base.config

        # calling S3 class init will call Aws class init which will retrieve temporary aws credentials and set env vars
        self.s3 = S3()
        # aws env vars are set by above s3 class instantiation
        self.aws_access_key_id = self.s3.aws_access_key_id
        self.aws_secret_access_key = self.s3.aws_secret_access_key
        self.aws_default_region = self.s3.aws_default_region

        self.today = datetime.datetime.utcnow().strftime("%Y-%m-%d")

        self.created_before = created_before
        self.created_after = created_after
        self.project_gid = self.gv['project_gid']
        self.tasks_exclude = eval(self.gv['tasks_exclude'])
        self.s3_bucket = self.gv['s3_bucket']
        self.min_fields_present_cnt = self.gv['min_fields_present_cnt']
        self.required_fields = eval(self.gv['required_fields'])
        self.s3_filename = self.project_gid + '/' + self.created_before + '_to_' + self.created_after + '.json'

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
            if self.parent.created_before is not None or self.parent.created_after is not None:
                if self.parent.created_before:
                    condition = condition + "&created_on.before=" + self.parent.created_before
                if self.parent.created_after:
                    condition = condition + "&created_on.after=" + self.parent.created_after
            tasks = self.asana.tasks_search('completed=false&projects.all=%s%s' % (self.parent.project_gid, condition))
            actionable_tasks = []
            for task in tasks['data']:
                # print(task)
                if task['gid'] in self.parent.tasks_exclude:
                    continue

                # print(task['gid'])
                fields = self.asana.ret_task_fields(task['gid'])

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
            asana = Asanatos3.AsanaOperations(self)
            tasks = asana.get_tasks()
            # print(tasks)
            # escape quotes and remove '[' and ']' at beginning and end of line
            tasks = str(tasks).replace('"', "\'").replace("'", '"').replace('None', '""')[1:-1]
            print(tasks)
            # split each array into new lines
            tasks = tasks.replace('"},', '"},\n')
            print(tasks)
            self.parent.s3.put_object(tasks, self.parent.s3_bucket, self.parent.s3_filename)

    ########################## M A I N #######################

    def main(self):
        """ main program """

        asana = Asanatos3.AsanaOperations(self)
        asana.write_to_s3()

        # tasks = asana.get_tasks()
        # # print(tasks)
        # # escape quotes and remove '[' and ']' at beginning and end of line
        # tasks = str(tasks).replace('"', "\'").replace("'", '"').replace('None', '""')[1:-1]
        # print(tasks)
        # tasks = tasks.replace('"},', '"},\n')
        # print(tasks)
        # key_name = self.project_gid + '/' + self.created_before + '_to_' + self.created_after + '.json'
        # self.s3.put_object(tasks, self.s3_bucket, key_name)


class Launcher:
    """ Launch the ETL job """

    def __init__(self):
        parser = argparse.ArgumentParser(description='Procurement Requests')
        parser.add_argument("--config_file", help="Configuration filename where configuration section can be found",
                            type=str)
        parser.add_argument("--config_section", help="Configuration section to execute", type=str)
        parser.add_argument("--created_before", help='Pull tasks created before this date (YYYY-MM-DD)')
        parser.add_argument("--created_after", help='Pull tasks created after this date (YYYY-MM-DD)')
        self.args = parser.parse_args()

    def launch(self):
        pr = Asanatos3(self.args.config_file, self.args.config_section, self.args.created_before, self.args.created_after)
        pr.main()


##########
## MAIN ##
##########

if __name__ == "__main__":
    run = Launcher()
    run.launch()
