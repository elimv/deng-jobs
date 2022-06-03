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


def run_job(python_filename: str, s3_bucket: str, table_suffix: str, database: str):
    dbh = DatabricksHook(
        databricks_host=DATABRICKS_HOST,
        databricks_login=DATABRICKS_LOGIN,
        databricks_password=DATABRICKS_PASSWORD,
        databricks_token=DATABRICKS_TOKEN,
    )
    filepath = os.path.join(os.path.dirname(__file__))
    script_file = os.path.join(filepath, "pyspark_codes", python_filename)
    if not os.path.exists(script_file):
        raise FileNotFoundError(f"file {script_file} doesn't exist")
    snowflake_user = os.getenv("SNOWFLAKE_USER", None)
    snowflake_password = os.getenv("SNOWFLAKE_PASSWORD", None)
    if not snowflake_password or not snowflake_user:
        raise ValueError("Missing environment variables SNOWFLAKE_USER or SNOWFLAKE_PASSWORD")
    params = [s3_bucket, table_suffix, database, snowflake_user, snowflake_password]
    dbh.submit_run_on_cluster_like(
        script_file,
        DATABRICKS_CLUSTER_NAME,
        "",
        libs=["snowflake-sqlalchemy"],
        existing_cluster=True,
        parameters=params,
    )


@click.command("AirDNA data ingestion command")
@click.option(
    "--script-to-run",
    type=str,
    required=True,
    help="Specify python filename that will be sent to databricks",
)
@click.option(
    "--bucket",
    type=str,
    help="Specify s3 bucket name where the Airdna files are located at",
    required=True,
)
@click.option(
    "--database",
    type=str,
    required=True,
    help="Specify database name that data should be read/write from/to",
)
@click.option(
    "--table-suffix",
    type=str,
    default="",
    help="Specify the test table suffix, this option only works in dev environment",
)
@click.option(
    "--dev",
    is_flag=True,
    default=False,
    help="Specify if you are running on dev or not a dev environment",
)
def main(script_to_run: str, bucket: str, database: str, table_suffix: str, dev: bool):
    if not dev and table_suffix != "":
        raise ValueError("--table-suffix option only works in dev environment")
    LOG.info("About to start databricks for {}".format(script_to_run))
    run_job(script_to_run, bucket, table_suffix, database)


if __name__ == "__main__":
    main()
