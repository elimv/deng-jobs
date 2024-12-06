import click
import shutil
import subprocess
from datetime import datetime
from dengbase import logger
from pathlib import Path


def setup_temp_dir(feed_name: str, date_str: str) -> Path:
    """Create and return temp directory path"""
    temp_dir = Path(f"/tmp/marriott_feeds/{feed_name}/{date_str}")
    temp_dir.mkdir(parents=True, exist_ok=True)
    return temp_dir


@click.command()
@click.option("--feed-name", required=True, help="Name of feed name to be ingested")
@click.option(
    "--date",
    type=click.DateTime(),
    default=lambda: datetime.now(),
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
    date: datetime,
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
    date_str = date.strftime("%Y%m%d")
    temp_dir = setup_temp_dir(feed_name, date_str)

    source_prefix = (
        f"s3://{source_bucket}/owner_franchise_feed_extract/{owner_id}/{feed_name}/dt={date_str}"
    )
    target_prefix = f"s3://{target_bucket}/raw/marriott/{feed_name}/{date_str}"

    try:
        sync_marriott_s3_to_local(
            source_prefix=source_prefix,
            temp_dir=temp_dir,
            marriott_aws_access_key_id=marriott_aws_access_key_id,
            marriott_aws_secret_access_key=marriott_aws_secret_access_key,
            marriott_aws_default_region=marriott_aws_default_region,
        )

        if not any(temp_dir.iterdir()):
            raise Exception(f"No files found in source prefix: {source_prefix}")

        sync_local_to_sonder_s3(
            temp_dir=temp_dir,
            target_prefix=target_prefix,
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
    source_prefix: str,
    temp_dir: str,
    marriott_aws_access_key_id: str,
    marriott_aws_secret_access_key: str,
    marriott_aws_default_region: str,
) -> None:

    credentials_env_dict = {
        "AWS_ACCESS_KEY_ID": marriott_aws_access_key_id,
        "AWS_SECRET_ACCESS_KEY": marriott_aws_secret_access_key,
        "AWS_DEFAULT_REGION": marriott_aws_default_region,
    }

    logger.info(f"Syncing from Marriott S3 bucket `{source_prefix}` to local file system")
    cmd_download = f"aws s3 sync {source_prefix} {temp_dir}"
    subprocess.run(cmd_download, check=True, env=credentials_env_dict)


def sync_local_to_sonder_s3(
    *,
    temp_dir: Path,
    target_prefix: str,
) -> None:
    logger.info(f"Syncing from {temp_dir} to {target_prefix}")
    cmd_upload = f"aws s3 sync {temp_dir} {target_prefix}"
    subprocess.run(cmd_upload, shell=True, check=True)
    logger.info("Upload completed successfully")


if __name__ == "__main__":
    sync_files()
