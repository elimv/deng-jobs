import click
import os
import shutil
import subprocess
from datetime import date
from dengbase.logger import logger
from pathlib import Path

DESTINATION_PREFIX = "raw/marriott"


def setup_temp_dir(feed_name: str, report_date: date) -> Path:
    """Create and return temp directory path"""
    temp_dir = Path(f"/tmp/marriott_feeds/{feed_name}/{report_date.strftime('%Y-%m-%d')}")
    temp_dir.mkdir(parents=True, exist_ok=True)
    return temp_dir


@click.command()
@click.option("--feed-name", required=True, help="Name of feed name to be ingested")
@click.option(
    "--report-date",
    type=click.DateTime(),
    default=lambda: date.today(),
    help="Date to process in YYYY-MM-DD format",
)
@click.option("--owner-id", required=True, help="Sonder owner ID")
@click.option("--source-bucket", required=True, help="Marriott source S3 bucket")
@click.option("--target-bucket", required=True, help="Sonder target S3 bucket")
@click.option(
    "--marriott-aws-access-key-id",
    required=True,
    help="Marriott AWS access key ID for source bucket, should come from secret manager",
)
@click.option(
    "--marriott-aws-secret-access-key",
    required=True,
    help="Marriott AWS secret access key for source bucket, should come from secret manager",
)
@click.option(
    "--marriott-aws-default-region",
    required=True,
    help="Marriott AWS default region for source bucket",
)
def sync_files(
    feed_name: str,
    report_date: date,
    owner_id: str,
    source_bucket: str,
    target_bucket: str,
    marriott_aws_access_key_id: str,
    marriott_aws_secret_access_key: str,
    marriott_aws_default_region: str,
):
    """
    Sync Marriott feed files from source S3 to local filesystem, then to target S3.
    Expects credentials for Marriott's S3 bucket to be stored in AWS Secret Manager.
    """
    temp_dir = setup_temp_dir(feed_name, report_date)

    source_uri = generate_source_uri(source_bucket, owner_id, feed_name, report_date)
    target_uri = generate_target_uri(target_bucket, feed_name, report_date)

    try:
        sync_marriott_s3_to_local(
            source_uri=source_uri,
            temp_dir=temp_dir,
            marriott_aws_access_key_id=marriott_aws_access_key_id,
            marriott_aws_secret_access_key=marriott_aws_secret_access_key,
            marriott_aws_default_region=marriott_aws_default_region,
        )

        if not any(temp_dir.iterdir()):
            raise Exception(f"No files found in source uri: {source_uri}")

        sync_local_to_sonder_s3(
            temp_dir=temp_dir,
            target_uri=target_uri,
        )

    except subprocess.CalledProcessError as e:
        logger.error(f"Sync failed: {str(e)}")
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
    temp_dir: str,
    marriott_aws_access_key_id: str = "",
    marriott_aws_secret_access_key: str = "",
    marriott_aws_default_region: str = "",
) -> None:

    credentials_env_dict = {
        "AWS_ACCESS_KEY_ID": marriott_aws_access_key_id,
        "AWS_SECRET_ACCESS_KEY": marriott_aws_secret_access_key,
        "AWS_DEFAULT_REGION": marriott_aws_default_region,
    }

    logger.info(f"Syncing from Marriott S3 bucket `{source_uri}` to local file system")
    cmd_download = ["aws", "s3", "sync", f"{source_uri}", f"{temp_dir}"]

    env = os.environ.copy()
    env.update(credentials_env_dict)
    subprocess.run(args=cmd_download, env=env, capture_output=True, check=True)
    logger.info("Download completed successfully")


def sync_local_to_sonder_s3(
    *,
    temp_dir: Path,
    target_uri: str,
) -> None:
    logger.info(f"Syncing from {temp_dir} to {target_uri}")
    cmd_upload = f"aws s3 sync {temp_dir} {target_uri}"
    subprocess.run(cmd_upload, shell=True, check=True, capture_output=True)
    logger.info("Upload completed successfully")


def generate_source_uri(
    source_bucket: str, owner_id: str, feed_name: str, report_date: date
) -> str:
    source_prefix = generate_source_prefix(owner_id, feed_name, report_date)
    return f"s3://{source_bucket}/{source_prefix}"


def generate_source_prefix(owner_id: str, feed_name: str, report_date: date) -> str:
    return (
        f"owner_franchise_feed_extract/{owner_id}/{feed_name}/dt={report_date.strftime('%Y%m%d')}"
    )


def generate_target_uri(target_bucket: str, feed_name: str, report_date: date) -> str:
    return f"s3://{target_bucket}/{generate_target_prefix(feed_name, report_date)}"


def generate_target_prefix(feed_name: str, report_date: date) -> str:
    return f"{DESTINATION_PREFIX}/{feed_name}/{report_date.strftime('%Y-%m-%d')}"


if __name__ == "__main__":
    sync_files()
