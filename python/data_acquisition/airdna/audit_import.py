import os
import pandas as pd
import re
from dengbase.aws.s3_hook import S3Hook
from dengbase.sonder_snowflake import SonderSnowflake

from python.snowflake_default_config import get_snowflake_default_config

snowflake_default_config = get_snowflake_default_config()

os.environ["CONFIG_ENV"] = "dev"


def import_log(s3, sf_engine, db, path, type):
    files = s3.list_keys("sonder-datalake-production", prefix=path)

    print(db)

    for each_file in files:
        if each_file.endswith(".csv"):
            print(each_file)
            res = re.search("^(.*/)([^/]*)$", each_file)
            if res.group is not None:
                download_file = res.group(2)
                s3.download_file("sonder-datalake-production", each_file, download_file)
                with open("{}".format(download_file), mode="rb") as f:
                    df = pd.read_csv(f, escapechar="\\")
                    for index, row in df.iterrows():
                        # insert into table
                        insert_str = "insert into {}.airdna_monitoring.data_job_history select \
                    '{}', '{}', '{}', '{}', '{}', parse_json('{}'), '{}', {}".format(
                            db,
                            type,
                            row["snapshot_date"],
                            row["report_date"],
                            row["count"],
                            row["city"],
                            row["data"],
                            row["last_xformed"],
                            row["last_xformed_ts"],
                        )
                        print(
                            "loading {}, {}, {}".format(
                                row["city"], row["snapshot_date"], row["count"]
                            )
                        )
                        sf_engine.execute(insert_str)

                    s3.copy_object(
                        each_file,
                        each_file.replace("logging", "archive/logging"),
                        "sonder-datalake-production",
                        "sonder-datalake-production",
                    )
                    s3.delete_objects("sonder-datalake-production", each_file)
            else:
                raise Exception("Unable to parse {}".format(each_file))
        else:
            print(each_file)
            s3.copy_object(
                each_file,
                each_file.replace("logging", "archive/logging"),
                "sonder-datalake-production",
                "sonder-datalake-production",
            )
            s3.delete_objects("sonder-datalake-production", each_file)


def main():
    aws_access_key_id = os.getenv("AWS_ACCESS_KEY_ID")
    aws_secret_access_key = os.getenv("AWS_SECRET_ACCESS_KEY")

    S3 = S3Hook(aws_access_key_id=aws_access_key_id, aws_secret_access_key=aws_secret_access_key)

    try:

        sf = SonderSnowflake(
            user=os.getenv("SNOWFLAKE_USER"),
            password=os.getenv("SNOWFLAKE_PASSWORD"),
            schema="airdna_monitoring",
            database=snowflake_default_config.database,
            account=snowflake_default_config.account,
            role=snowflake_default_config.role,
            warehouse=snowflake_default_config.warehouse,
        )

        results = sf.execute("select current_version()").fetchone()
        print(results[0])

        import_log(S3, sf, sf.database, "airdna/logging/daily_properties_new", "daily_properties")
        import_log(S3, sf, sf.database, "airdna/logging/daily_calendars_new", "calendar_snapshots")
    finally:
        sf.close()


if __name__ == "__main__":
    main()
