import click
import random
from botocore.waiter import WaiterError
from datetime import datetime
from dengbase.aws.emr.cluster_config import ClusterConfig
from dengbase.aws.emr.emr import Emr
from dengbase.aws.emr.pyspark_jobspec_config import PySparkJobSpec
from dengbase.aws.emr.pyspark_step_arguments import PySparkStepArguments
from dengbase.util import Util
from pathlib import Path

LOG = Util.get_logger(__name__)


def run_job(
    python_filename: str,
    branch: str,
    data_name: str,
    s3_bucket: str,
    database: str,
    role: str,
    warehouse: str,
):
    utc_time = datetime.utcnow().strftime("%Y-%m-%d_%H_%M_%S")
    cluster_name = f"airdna_{data_name}_{utc_time}"

    archive = f"s3://deng-jobs/venv/{branch}/deng_jobs.tar.gz#environment"

    pyspark_script = f"s3://deng-jobs/scripts/{branch}/{python_filename}"

    cluster_config = ClusterConfig.instance_from_config_file(
        config_file=Path(__file__).parent / "config/cluster_config.json"
    )

    pyspark_script_params = [s3_bucket, database, role, warehouse]

    step = (
        PySparkStepArguments()
        .set_pyspark_script(pyspark_script)
        .set_spark_args(pyspark_script_params)
        .set_archives(archive)
        .set_packages(
            "net.snowflake:snowflake-jdbc:3.13.22,"
            "net.snowflake:spark-snowflake_2.12:2.11.0-spark_3.3"
        )
    )

    job_spec = (
        PySparkJobSpec()
        .set_pyspark_job_step(step)
        .set_spark_conf("spark.sql.shuffle.partitions", 200)
        .set_spark_conf("spark.executor.cores", "2")
        .set_spark_conf("spark.executor.memory", "10g")
        .set_spark_conf("spark.sql.adaptive.join.enabled", "true")
        .set_spark_conf("spark.sql.sources.partitionOverwriteMode", "dynamic")
        .set_spark_conf("spark.executor.instances", 80)
    )

    LOG.info(f"job_spec = {job_spec.to_aws()}")

    cluster_id = "unknown"
    emr = Emr()

    random.seed()
    try:
        cluster_id, _ = emr.start_cluster(
            cluster_name, "s3://aws-logs-emr-us-east-1/elasticmapreduce/", cluster_config
        )
        LOG.info(f"Wait for cluster {cluster_name} [{cluster_id}] to be running")
        poll_interval = random.randrange(60, 180)
        LOG.info(f"Wait for cluster to run, polling every {poll_interval} seconds")
        emr.wait_for_cluster_to_run(cluster_id, poll_interval=poll_interval)
        LOG.info("Submit job to cluster")
        step = emr.submit_spark_job_to_cluster(cluster_id, [job_spec])
        poll_interval = random.randrange(60, 180)
        LOG.info(f"Wait for job to finish, polling every {poll_interval} seconds")
        emr.wait_for_job_to_finish(cluster_id, step[0], poll_interval=poll_interval)
    except WaiterError as w_error:
        raise ValueError(
            f"Failed to wait on cluster or step {cluster_name}:{cluster_id}"
        ) from w_error
    except Exception as error:
        raise ValueError(f"Failed to run code on emr {cluster_name}:{cluster_id}") from error
    finally:
        emr.stop_cluster([cluster_id])


# def run_job(python_filename: str, s3_bucket: str, database: str, role: str, warehouse: str):
#     dbh = DatabricksHook(
#         databricks_host=DATABRICKS_HOST,
#         databricks_login=DATABRICKS_LOGIN,
#         databricks_password=DATABRICKS_PASSWORD,
#         databricks_token=DATABRICKS_TOKEN,
#     )
#     filepath = os.path.join(os.path.dirname(__file__))
#     script_file = os.path.join(filepath, "pyspark_codes", python_filename)
#     if not os.path.exists(script_file):
#         raise FileNotFoundError(f"file {script_file} doesn't exist")
#     snowflake_user = os.getenv("SNOWFLAKE_USER", None)
#     snowflake_password = os.getenv("SNOWFLAKE_PASSWORD", None)
#     if not snowflake_password or not snowflake_user:
#         raise ValueError("Missing environment variables SNOWFLAKE_USER or SNOWFLAKE_PASSWORD")
#     params = [s3_bucket, database, role, warehouse, snowflake_user, snowflake_password]
#     dbh.submit_run_on_cluster_like(
#         script_file,
#         DATABRICKS_CLUSTER_NAME,
#         "",
#         libs=["snowflake-sqlalchemy"],
#         existing_cluster=True,
#         parameters=params,
#     )


@click.command("AirDNA data ingestion command")
@click.option(
    "--script-to-run",
    type=str,
    required=True,
    help="Specify python filename to run on emr. The file should already be in "
    "s3://deng-jobs/script",
)
@click.option(
    "--branch",
    type=str,
    help="Specify the branch of the spark code",
    required=True,
)
@click.option(
    "--data_name",
    type=str,
    help="Specify the name of the airdna data",
    required=True,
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
    "--role",
    type=str,
    default="DATA",
    help="Specify snowflake role to use for data ingestion",
)
@click.option(
    "--warehouse",
    type=str,
    default="DATA",
    help="Specify snowflake warehouse to use for data ingestion",
)
def main(
    script_to_run: str,
    branch: str,
    data_name: str,
    bucket: str,
    database: str,
    role: str,
    warehouse: str,
):
    LOG.info(f"Start job for {script_to_run}")
    run_job(script_to_run, branch, data_name, bucket, database, role, warehouse)


if __name__ == "__main__":
    main()
