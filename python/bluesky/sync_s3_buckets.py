import click
import json
import os
import shutil
import subprocess
from datetime import date
from dengbase.aws.secrets_manager import SecretsManager
from dengbase.logger import logger
from pathlib import Path

from .errors import NoFilesInMarriottBucket

DESTINATION_PREFIX = "marriott-fdf/raw"


def setup_temp_dir(feed_name: str, report_date: date) -> Path:
    """Create and return temp directory path"""
    temp_dir = Path(f"/tmp/marriott_feeds/{feed_name}/{report_date.strftime('%Y-%m-%d')}")
    temp_dir.mkdir(parents=True, exist_ok=True)
    return temp_dir


@click.command(
    help=(
        """Sync Marriott feed files from source S3 to local filesystem, then to Sonder's S3.
        Requires credentials for Marriott's S3 bucket to be stored in AWS Secret Manager.
        """
    )
)
@click.option("--feed-name", required=True, help="Name of feed name to be ingested")
@click.option(
    "--report-date",
    type=click.DateTime(formats=["%Y-%m-%d"]),
    default=lambda: date.today(),
    help="Date to process in YYYY-MM-DD format",
)
@click.option("--owner-id", required=True, help="Sonder owner ID")
@click.option("--source-bucket", required=True, help="Marriott source S3 bucket")
@click.option("--target-bucket", required=True, help="Sonder target S3 bucket")
@click.option(
    "--environment",
    required=True,
    type=click.Choice(["development", "staging", "production"]),
    help="Specifies which config details to use based on the environment",
)
def sync_files(
    feed_name: str,
    report_date: date,
    owner_id: str,
    source_bucket: str,
    target_bucket: str,
    environment: str,
):
    temp_dir = setup_temp_dir(feed_name, report_date)

    source_uri = generate_source_uri(source_bucket, owner_id, feed_name, report_date, environment)
    target_uri = generate_target_uri(target_bucket, feed_name, report_date)
    try:
        sync_marriott_s3_to_local(
            source_uri=source_uri,
            temp_dir=temp_dir,
        )

        if not any(temp_dir.iterdir()):
            raise NoFilesInMarriottBucket(f"No files found in source uri: {source_uri}")

        sync_local_to_sonder_s3(
            temp_dir=temp_dir,
            target_uri=target_uri,
        )

    except subprocess.CalledProcessError as e:
        logger.error(f"Sync failed: {e.stderr.decode('utf-8')}")
        raise
    except Exception as e:
        logger.error(f"Error during sync: {str(e)}")
        raise
    finally:
        logger.info(f"Cleaning up temporary directory: {temp_dir}")
        shutil.rmtree(temp_dir, ignore_errors=True)


def sync_marriott_s3_to_local(
    *,
    source_uri: str,
    temp_dir: Path,
) -> None:

    aws_credentials = get_marriott_fdf_aws_credentials_from_env()

    logger.info(f"Syncing from Marriott S3 bucket `{source_uri}` to local file system")
    cmd_download = ["aws", "s3", "sync", source_uri, str(temp_dir)]
    env = os.environ.copy()
    env.update(aws_credentials)
    subprocess.run(args=cmd_download, env=env, capture_output=True, check=True)
    logger.info("Download completed successfully")


def get_marriott_fdf_aws_credentials_from_env() -> dict:
    secrets_manager = SecretsManager()
    secret = json.loads(secrets_manager.get_secret(os.environ["MARRIOTT_ACCESS_TOKEN_SECRET_NAME"]))
    aws_credentials = {
        "AWS_ACCESS_KEY_ID": secret["AWS_ACCESS_KEY_ID"],
        "AWS_SECRET_ACCESS_KEY": secret["AWS_SECRET_ACCESS_KEY"],
        "AWS_DEFAULT_REGION": secret["AWS_DEFAULT_REGION"],
    }
    if not all(aws_credentials.values()):
        raise ValueError(
            "Missing required environment variables for Marriott FDF AWS credentials: \n"
            f"{[key for key, value in aws_credentials.items() if not value]}"
        )
    return aws_credentials


def sync_local_to_sonder_s3(
    *,
    temp_dir: Path,
    target_uri: str,
) -> None:
    logger.info(f"Syncing from {temp_dir} to {target_uri}")
    cmd_upload = ["aws", "s3", "sync", str(temp_dir), target_uri]
    subprocess.run(args=cmd_upload, check=True, capture_output=True)
    logger.info("Upload completed successfully")


def generate_source_uri(
    source_bucket: str, owner_id: str, feed_name: str, report_date: date, environment: str
) -> str:
    source_prefix = generate_source_prefix(owner_id, feed_name, report_date, environment)
    return f"s3://{source_bucket}/{source_prefix}"


def generate_source_prefix(
    owner_id: str, feed_name: str, report_date: date, environment: str
) -> str:

    if environment.lower() == "production":
        return (
            f"owner_franchise_feed_extract/{owner_id}/"
            f"{feed_name}/dt={report_date.strftime('%Y%m%d')}"
        )
    else:
        return f"owner_franchise_feed_extract/{owner_id}/{feed_name}/"


def generate_target_uri(target_bucket: str, feed_name: str, report_date: date) -> str:
    return f"s3://{target_bucket}/{generate_target_prefix(feed_name, report_date)}"


def generate_target_prefix(feed_name: str, report_date: date) -> str:
    return f"{DESTINATION_PREFIX}/{feed_name}/{report_date.strftime('%Y-%m-%d')}"


if __name__ == "__main__":
    sync_files()
