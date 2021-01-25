import argparse
import datetime
import hashlib
import json
import os
import time
from configparser import ConfigParser
from dengbase.asana_api import Asana
from dengbase.aws.aws_hook import AwsHook
from dengbase.aws.glue import Glue
from dengbase.aws.s3 import S3
from dengbase.sonder_snowflake import SonderSnowflake
from dengbase.util import Util

from python.snowflake_default_config import get_snowflake_default_config
from python.utils.get_file_path import get_relative_file_path

snowflake_default_config = get_snowflake_default_config()


def read_cnf_file(config_file: str, config_section: str):
    parser = ConfigParser()
    parser.read(config_file)

    return parser[config_section]


class S3ToSnowflake:
    """Run Crawler on s3 and load data into Snowflake"""

    CRAWLER_WAIT_SECS = 10
    CRAWLER_TIMEOUT = 600
    ASANA_PROJ_GID = "1137732538091041"
    ASANA_TASKS_EXCLUDE = ["1137732538091045", "1137732538091043", "1137732538091048"]

    def __init__(self, config_file=None, config_section=None):
        """ constructor class"""
        self.util = Util()
        self.s3 = S3()
        self.gv = read_cnf_file(config_file=config_file, config_section=config_section)

        aws_creds = AwsHook().get_credentials(region_name="us-east-1")
        self.aws_role = AwsHook().get_caller_identity()
        self.aws_access_key_id = aws_creds[0]
        self.aws_secret_access_key = aws_creds[1]
        self.aws_session_token = aws_creds[2]
        self.aws_default_region = "us-east-1"

        self.today = datetime.datetime.utcnow().strftime("%Y-%m-%d")

    ####################################################################################
    class AsanaOperations:
        """Pull Asana data to process"""

        def __init__(self, parent):
            """constructor"""
            self.parent = parent
            self.asana = Asana(access_token=os.environ["ASANA_PAT"])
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
                "completed=false&projects.all=%s" % S3ToSnowflake.ASANA_PROJ_GID
            )
            actionable_tasks = []
            for task in tasks["data"]:
                if task["gid"] in S3ToSnowflake.ASANA_TASKS_EXCLUDE:
                    continue

                # print(task['gid'])
                fields = self.asana.ret_task_fields(task["gid"])

                ### check 0: cron schedule
                print(fields)
                cron_schedule = fields["cron_schedule__optional_"]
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
    class GlueCrawlOperations:
        """Inner class that contains Glue crawling operations """

        def __init__(self, parent, database, schema, table, s3_location):
            self.parent = parent
            # self.athena = Athena(aws_access_key_id=self.parent.aws_access_key_id,
            #                      aws_secret_access_key=self.parent.aws_secret_access_key,
            #                      aws_default_region=self.parent.aws_default_region)
            self.glue = Glue(
                aws_access_key_id=parent.aws_access_key_id,
                aws_secret_access_key=parent.aws_secret_access_key,
                aws_session_token=parent.aws_session_token,
                aws_default_region=parent.aws_default_region,
            )
            self.crawler_name = database + "_" + table
            self.database = database
            self.schema = schema
            self.table = table
            self.s3_location = s3_location
            (
                self.s3_bucket,
                self.s3_folder,
                self.s3_tail,
            ) = self.parent.s3.ret_s3_bucket_and_folder(s3_location)
            self.s3_tail = self.parent.util.ret_cleansed_name(self.s3_tail)

        def create_glue_crawler(self):
            """create glue crawler"""
            config = eval(self.parent.gv["glue_crawler"])
            # delete old glue crawler
            try:
                print("Delete crawler " + self.crawler_name)
                self.glue.delete_crawler(self.crawler_name)
                time.sleep(S3ToSnowflake.CRAWLER_WAIT_SECS)
            except:
                pass
            # create new glue crawler
            crawler = dict()
            crawler["name"] = self.crawler_name
            crawler["role"] = config["role"]
            crawler["description"] = "Asana load"
            crawler["database"] = self.database
            crawler["schema_change_policy"] = config["schema_change_policy"]
            crawler["configuration"] = config["configuration"]
            crawler["targets"] = {"S3Targets": []}
            crawler["targets"]["S3Targets"].append({"Path": self.s3_location})
            print("Create crawler " + self.crawler_name)
            self.glue.create_crawler(crawler)
            return crawler["name"]

        def wait_for_crawler_ready_state(self, crawler_name, timeout):
            total_secs_elapsed = 0
            # current_state = self.glue.get_crawler_state(crawler_name)
            while (
                self.glue.get_crawler_state(crawler_name).upper() != "READY"
                and total_secs_elapsed < timeout
            ):
                time.sleep(S3ToSnowflake.CRAWLER_WAIT_SECS)
                total_secs_elapsed = total_secs_elapsed + S3ToSnowflake.CRAWLER_WAIT_SECS
            if self.glue.get_crawler_state(crawler_name).upper() == "READY":
                return True
            if total_secs_elapsed >= timeout:
                self.parent.base.log(
                    __file__,
                    "Glue crawler %s not in READY state after %s seconds have elapsed."
                    % (crawler_name, str(timeout)),
                )
                return False

        # def load_table_partitions(self):
        #     """load data partitions into table"""
        #     sql = "msck repair table %s;" % self.table
        #     response = self.athena.start_query(self.database, sql)
        #     self.parent.base.log(__file__, sql + ' - ' + response)

        def update_table_details(self):
            """update serde and other parameters if file type is csv as lazyserde default is inadequate"""
            table_details = self.glue.get_table_details(self.database, self.s3_tail)
            # print(table_details)
            if table_details["StorageDescriptor"]["Parameters"]["classification"] == "csv":
                res = self.glue.update_table_details_csv(table_details, self.database, self.table)
                self.parent.base.log(__file__, str(res))

        def glue_crawl(self, crawler_name):
            """ glue crawl s3 """
            # create glue crawler
            if self.wait_for_crawler_ready_state(crawler_name, S3ToSnowflake.CRAWLER_TIMEOUT):
                # start glue crawler
                self.glue.start_crawler(crawler_name)
            if self.wait_for_crawler_ready_state(crawler_name, S3ToSnowflake.CRAWLER_TIMEOUT):
                # below is only for athena if we wanted to query the files in athena for validation
                # self.update_table_details()
                # self.load_table_partitions()
                pass

        def drop_glue_table(self):
            """ drop table if exists in preparation for new crawl """
            # below are 2 patterns we've observed Glue uses as table names after crawling
            try:
                print("Drop glue table %s" % self.crawler_name)
                self.glue.client.delete_table(DatabaseName=self.database, Name=self.crawler_name)
            except:
                pass
            try:
                print("Drop glue table %s" % self.table)
                self.glue.client.delete_table(DatabaseName=self.database, Name=self.table)
            except:
                pass

        def crawl_main(self, one_time_load):
            """ main entry point for glue crawl operations """
            # get crawler info if it already exists
            # crawler = self.glue.get_crawler(self.crawler_name)
            # if not crawler:
            #     print("crawler does not exist. Creating a new one")
            #     # create glue crawler
            self.create_glue_crawler()

            # start glue crawler
            self.glue_crawl(self.crawler_name)

            ## if (one time load) or (not one time load but crawler does not exist) then create glue crawler
            ## if one_time_load or not crawler:
            #     drop glue table if exists prior to crawling
            #     self.drop_glue_table()
            #     create glue crawler
            #     self.create_glue_crawler()

    ####################################################################################
    class SnowflakeOperations:
        """Inner class that takes care of Snowflake stage and table operations for csv files"""

        def __init__(self, parent, database, schema, table, s3_location, file_format):
            """constructor"""
            self.parent = parent
            self.database = database
            self.schema = schema
            self.table = table
            self.file_format = file_format
            self.db = SonderSnowflake(
                user=os.environ["SNOWFLAKE_USER"],
                password=os.environ["SNOWFLAKE_PASSWORD"],
                database=self.database,
                schema=self.schema,
                role=snowflake_default_config.role,
                warehouse=snowflake_default_config.warehouse,
                account=snowflake_default_config.account,
            )
            self.s3_location = s3_location
            (
                self.s3_bucket,
                self.s3_folder,
                self.s3_tail,
            ) = self.parent.s3.ret_s3_bucket_and_folder(s3_location)
            self.s3_tail = self.parent.util.ret_cleansed_name(self.s3_tail)

            self.sf_csv_load_format_name = "asana_csv"
            sf_stage_load_unique_name = hashlib.md5(self.s3_location.encode("utf-8")).hexdigest()
            self.sf_load_stage_name = self.parent.gv["sf_load_stage_name"].format(
                unique_name=sf_stage_load_unique_name
            )

            self.sf_json_load_format_name = "asana_json"
            self.json_table = "tmp_" + self.table

        ####### SnowflakeOperations: CSV specific #######

        def gen_sf_create_csv_file_format(self):
            """create snowflake file format to use for stage load"""
            sql = (
                "create or replace file format {format_name} type = '{file_format}' field_delimiter = ',' "
                'skip_header = 1 FIELD_OPTIONALLY_ENCLOSED_BY = \'"\' date_format = AUTO time_format = AUTO NULL_IF="";'.format(
                    format_name=self.sf_csv_load_format_name, file_format="csv"
                )
            )
            return sql

        def gen_sf_create_csv_stage(self):
            """create snowflake stage to use for loading data"""
            sql = (
                "create or replace stage {sf_load_stage_name} url = '{s3_stage_path}' "
                "file_format={file_format} credentials = (aws_role='{aws_role}')".format(
                    sf_load_stage_name=self.sf_load_stage_name,
                    s3_stage_path=self.s3_location,
                    file_format=self.sf_csv_load_format_name,
                    aws_role="arn:aws:iam::382627676829:role/snowflake_s3_access_role",
                )
            )  # self.parent.aws_role['Arn'])
            print(sql)
            return sql

        def gen_sf_create_csv_table(self, cols_meta):
            """generate create table statement"""
            sql = "create table " + self.schema + "." + self.table + " ("
            for field in cols_meta:
                column = self.parent.util.ret_cleansed_name(field["Name"])
                # if re.match('(.*_date|^date_dt$|.*_timestamp|^timestamp$)', column):
                #     sql = sql + '\n' + column + ' timestamp_ntz,'
                # else:
                sql = sql + " " + column + " " + field["Type"] + ","
            sql = sql[:-1] + ")"
            # print(sql)
            return sql

        def create_sf_csv_stage(self):
            """create snowflake stage"""
            cs = self.db.ctx.cursor()
            try:
                sql = self.gen_sf_create_csv_file_format()
                print(sql)
                cs.execute(sql)
                sql = self.gen_sf_create_csv_stage()
                print(sql)
                cs.execute(sql)
            except Exception as e:
                # default error message
                cs.close()
                print(str(e))
                return str(e)
            finally:
                cs.close()
                return None

        ####### SnowflakeOperations: N specific #########

        def gen_sf_create_json_file_format(self):
            """create snowflake file format to use for stage load"""
            sql = "create or replace file format {format_name} type = '{file_format}' strip_outer_array = true;".format(
                format_name=self.sf_json_load_format_name, file_format="json"
            )
            return sql

        def gen_sf_create_json_stage(self):
            """create snowflake stage to use for loading data"""
            sql = """create or replace stage {sf_load_stage_name} url = '{s3_stage_path}' file_format={file_format}
                    credentials = (aws_key_id='{aws_key_id}' aws_secret_key = '{aws_secret_key}')""".format(
                sf_load_stage_name=self.sf_load_stage_name,
                s3_stage_path=self.s3_location,
                file_format=self.sf_json_load_format_name,
                aws_key_id=self.parent.aws_access_key_id,
                aws_secret_key=self.parent.aws_secret_access_key,
            )
            return sql

        def gen_sf_create_json_load_table(self):
            """generate create table statement"""
            sql = (
                "create or replace table "
                + self.schema
                + "."
                + self.json_table
                + " (value variant);"
            )
            return sql

        def gen_sf_rebuild_json_final_table(self, cols_meta):
            """generate recreate table statement"""
            sql = "create or replace table " + self.schema + "." + self.table + " ("
            for field in cols_meta:
                column = self.parent.util.ret_cleansed_name(field["Name"])
                sql = sql + " " + column + ","
            sql = sql[:-1] + ") as select distinct "
            for field in cols_meta:
                column = self.parent.util.ret_cleansed_name(field["Name"])
                sql = sql + " value:" + column + "::string,"
            sql = sql[:-1] + " from " + self.schema + ".tmp_" + self.table + ";"
            return sql

        def create_sf_json_stage(self):
            """create snowflake stage"""
            cs = self.db.ctx.cursor()
            try:
                sql = self.gen_sf_create_json_file_format()
                print(sql)
                result = cs.execute(sql)
                print(result)
                sql = self.gen_sf_create_json_stage()
                print(sql[:30])
                cs.execute(sql)
            except Exception as e:
                # default error message
                print(e)
                cs.close()
                return str(e)
            finally:
                cs.close()
                return None

        ####### SnowflakeOperations: Common Functions #########

        def ret_sf_max_last_load_time(self):
            """return max last_load_time"""
            sql = """select max(to_varchar(last_load_time)) as maxts from information_schema.load_history
                    where schema_name = '%s' and table_name = '%s'""" % (
                self.schema.upper(),
                self.table.upper(),
            )
            # print(sql)
            rows = self.db.ret_query(sql)
            # print(rows)
            return rows[0]["MAXTS"]

        def ret_sf_load_result(self, last_load_time):
            """return records of loads"""
            result = ""
            sql = """select to_varchar(last_load_time, 'YYYY-MM-DD HH24:MI') as last_load_time, file_name, status, first_error_message, row_count, row_parsed from information_schema.load_history
                    where last_load_time > '%s' and schema_name = '%s' and table_name = '%s';""" % (
                last_load_time,
                self.schema.upper(),
                self.table.upper(),
            )
            # print(sql)
            rows = self.db.ret_query(sql)
            for row in rows:
                result = result + "\n" + str(row)
            return result

        def gen_sf_copy_load(self, table_name):
            """generate copy command"""
            sql = "copy into " + self.schema + "." + table_name + " from "
            sql = sql + " @" + self.sf_load_stage_name + " on_error = 'skip_file'"
            return sql

        def load_into_snowflake(self, cols_meta):
            """execute Snowflake commands"""
            result = None
            # create staging area in snowflake
            if self.file_format == "csv":
                result = self.create_sf_csv_stage()
            elif self.file_format == "json":
                result = self.create_sf_json_stage()
            if result is not None:
                # error occurred
                return result

            # commence loading operations
            cs = self.db.ctx.cursor()
            try:
                # check if table already exists in snowflake
                sf_table_meta = self.db.ret_table_metadata(self.database, self.schema, self.table)
                print(sf_table_meta)
                if len(sf_table_meta) > 0:
                    # table already exists in snowflake
                    # future improvement: update schema in snowflake if schema mismatch
                    print(self.table + " already exists in snowflake")
                else:
                    # create table in snowflake since table does not exist yet
                    if self.file_format == "csv":
                        sql = self.gen_sf_create_csv_table(cols_meta)
                    elif self.file_format == "json":
                        sql = self.gen_sf_create_json_load_table()
                    print(sql)
                    cs.execute(sql)

                # save max last_load_time from snowflake information_schema.load_history before executing copy
                last_load_time = self.ret_sf_max_last_load_time()
                print(last_load_time)

                if self.file_format == "csv":
                    # execute copy command in snowflake to load data from staging area
                    sql = self.gen_sf_copy_load(self.table)
                    print(sql)
                    print("self.db.execute(sql)")
                    self.db.execute(sql)
                elif self.file_format == "json":
                    sql = self.gen_sf_copy_load(self.json_table)
                    print(sql)
                    cs.execute(sql)
                    sql = self.gen_sf_rebuild_json_final_table(cols_meta)
                    print(sql)
                    cs.execute(sql)

                # return copy output
                result = self.ret_sf_load_result(last_load_time)
                print(result)
                print("RESULT")

            except Exception as e:
                # default error message
                print(str(e))
                cs.close()
                return str(e)

            finally:
                cs.close()
                return result

    ########################## M A I N #######################

    def main(self):
        """ main program """

        asana = S3ToSnowflake.AsanaOperations(self)
        tasks = asana.get_tasks()
        print(tasks)
        for task in tasks:
            # print(task)
            database = self.util.ret_cleansed_name(task["database"])
            schema = self.util.ret_cleansed_name(task["schema"])
            table = self.util.ret_cleansed_name(task["table"])
            s3_location = task["s3_location"]
            (s3_bucket, s3_folder, s3_tail) = self.s3.ret_s3_bucket_and_folder(s3_location)
            s3_tail = self.util.ret_cleansed_name(s3_tail)

            if not task["cron_schedule__optional_"]:
                # no value in cron schedule means it's a one time load
                one_time_load = True
            else:
                one_time_load = False

            # crawl s3 location to derive schema
            glue_ops = S3ToSnowflake.GlueCrawlOperations(self, database, schema, table, s3_location)
            glue_ops.crawl_main(one_time_load)

            # grab metadata about table from glue catalog; schema needed for creating table in snowflake
            table_details = glue_ops.glue.get_table_details(database, s3_tail)
            cols_meta = table_details["StorageDescriptor"]["Columns"]

            # identify file format of files to load
            if "json" in table_details["Parameters"]["classification"].lower():
                file_format = "json"
            elif "csv" in table_details["Parameters"]["classification"].lower():
                file_format = "csv"
            else:
                print(
                    "File format not supported: %s" % table_details["Parameters"]["classification"]
                )
                return
            print("File format is %s" % file_format)

            # begin snowflake operations to load files
            sf_ops = S3ToSnowflake.SnowflakeOperations(
                self, database, schema, table, s3_location, file_format
            )
            result = sf_ops.load_into_snowflake(cols_meta)
            if result:
                print(asana.asana.add_comment(task["gid"], json.dumps(result)))
            # else:
            #     print(
            #         asana.asana.add_comment(
            #             task['gid'],
            #             "Job finished running.Nothing new to add."))

            # mark task resolved if one time load
            if one_time_load:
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
        s3sf = S3ToSnowflake(
            config_file=get_relative_file_path(
                file_path=self.args.config_file, caller_file_path=__file__
            ),
            config_section=self.args.config_section,
        )
        s3sf.main()


##########
## MAIN ##
##########

if __name__ == "__main__":
    run = Launcher()
    run.launch()
