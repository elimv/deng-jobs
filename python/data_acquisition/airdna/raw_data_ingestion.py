import click
import os
from dengbase.databricks_hook import DatabricksHook
from dengbase.util import Util

LOG = Util.get_logger(__name__)


DATABRICKS_HOST = "dbc-e73e91a3-52bb.cloud.databricks.com"
DATABRICKS_LOGIN = os.environ.get("DATABRICKS_LOGIN")
DATABRICKS_PASSWORD = os.environ.get("DATABRICKS_PASSWORD")
DATABRICKS_TOKEN = os.environ.get("DATABRICKS_TOKEN")

DATABRICKS_CLUSTER_NAME = "airdna_ingestion_cluster"


def run_job(python_filename: str, environment: str, s3_bucket: str, table_suffix: str):
    dbh = DatabricksHook(
        databricks_host=DATABRICKS_HOST,
        databricks_login=DATABRICKS_LOGIN,
        databricks_password=DATABRICKS_PASSWORD,
        databricks_token=DATABRICKS_TOKEN,
    )
    filepath = os.path.join(os.path.dirname(__file__))
    script_file = os.path.join(filepath, "pyspark_codes", python_filename)
    script_file = resolve_script_file(script_file)
    params = [environment, s3_bucket, table_suffix]
    dbh.submit_run_on_cluster_like(
        script_file,
        DATABRICKS_CLUSTER_NAME,
        "",
        libs=["snowflake-sqlalchemy"],
        existing_cluster=True,
        parameters=params,
    )


def resolve_script_file(script_file: str) -> str:
    _, tail = os.path.split(script_file)
    modified_file_name = os.path.join("/tmp/", tail)
    snowflake_user = os.getenv("AIRDNA_SNOWFLAKE_USER", None)
    snowflake_password = os.getenv("AIRDNA_SNOWFLAKE_PASSWORD", None)
    if not snowflake_password or not snowflake_user:
        raise ValueError(
            "Missing environment variables AIRDNA_SNOWFLAKE_USER or AIRDNA_SNOWFLAKE_PASSWORD"
        )
    with open(script_file, "r") as f:
        data = f.read()
        data = data.replace("<snowflake_user>", snowflake_user).replace(
            "<snowflake_password>", snowflake_password
        )
    with open(modified_file_name, "w") as f:
        f.write(data)
    return modified_file_name


@click.command("AirDNA data ingestion command")
@click.argument("python_filename")
@click.argument("environment")
@click.argument("s3_bucket")
@click.argument("table_suffix")
def main(python_filename, environment, s3_bucket, table_suffix):
    print("About to start databricks for {} env={}".format(python_filename, environment))
    run_job(python_filename, environment, s3_bucket, table_suffix)


if __name__ == "__main__":
    main()
