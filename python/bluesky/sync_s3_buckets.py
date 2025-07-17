import base64
import click
import json
import os
import shutil
import subprocess
from datetime import date
from dengbase.aws.secrets_manager import SecretsManager
from dengbase.gpg_decryptor import GpgEncryptionHandler
from dengbase.logger import logger
from pathlib import Path

from .errors import NoFilesInMarriottBucket

FDF_DESTINATION_PREFIX = "marriott-fdf/raw"
SUPPLEMENTARY_DESTINATION_PREFIX = "marriott-supplementary/raw"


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
@click.option(
    "--source-prefix",
    default=None,
    help="S3 prefix name to use",
    callback=lambda c, p, v: v or c.params["feed_name"],
)
@click.option("--feed-name", required=True, help="Name of feed name to be ingested")
@click.option(
    "--report-date",
    type=click.DateTime(formats=["%Y-%m-%d %H:%M:%S%z", "%Y-%m-%dT%H:%M:%S%z", "%Y-%m-%d"]),
    default=lambda: date.today(),
    help="Date to process in YYYY-MM-DD format",
    callback=lambda ctx, param, value: value.date(),
)
@click.option("--owner-id", required=True, help="Sonder owner ID")
@click.option("--source-bucket", required=True, help="Marriott source S3 bucket")
@click.option("--target-bucket", required=True, help="Sonder target S3 bucket")
@click.option("--is-encrypted", is_flag=True, help="If set, it will decrypt the files")
@click.option(
    "--is-supplementary-report",
    is_flag=True,
    help="If set, it will override the default FDF path.",
)
@click.option(
    "--date-format",
    type=click.Choice(["%Y%m%d", "%Y-%m-%d"]),
    default="%Y%m%d",
    help="""
        Date format (in Python's strftime style) that will be used when formatting dates
        in the source prefix path. Default: %Y%m%d (e.g., 20240506).
    """,
)
def sync_files(
    source_prefix: str,
    feed_name: str,
    report_date: date,
    owner_id: str,
    source_bucket: str,
    target_bucket: str,
    is_encrypted: bool,
    is_supplementary_report: bool,
    date_format: str,
):
    temp_dir = setup_temp_dir(feed_name, report_date)

    source_uri = generate_source_uri(
        source_bucket, owner_id, source_prefix, report_date, date_format, is_supplementary_report
    )
    target_uri = generate_target_uri(
        target_bucket, feed_name.lower(), report_date, is_supplementary_report
    )
    try:
        sync_marriott_s3_to_local(
            source_uri=source_uri,
            temp_dir=temp_dir,
        )

        if not any(temp_dir.iterdir()):
            raise NoFilesInMarriottBucket(f"No files found in source uri: {source_uri}")

        convert_files_to_lowercase(temp_dir)

        if is_encrypted:
            decrypt_files(temp_dir)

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
    run_result = subprocess.run(args=cmd_download, env=env, capture_output=True)
    if run_result.returncode != 0:
        raise subprocess.CalledProcessError(
            run_result.returncode, cmd_download, run_result.stdout, run_result.stderr
        )
    logger.info("Download completed successfully")


def get_marriott_fdf_aws_credentials_from_env() -> dict:
    try:
        os.environ["MARRIOTT_ACCESS_TOKEN_SECRET_NAME"]
    except KeyError:
        raise ValueError(
            "MARRIOTT_ACCESS_TOKEN_SECRET_NAME environment variable, "
            "pointing to the AWS Secret Manager secret name, is required"
        )
    secrets_manager = SecretsManager()
    secret = json.loads(secrets_manager.get_secret(os.environ["MARRIOTT_ACCESS_TOKEN_SECRET_NAME"]))
    aws_credentials = {
        "AWS_ACCESS_KEY_ID": secret["AWS_ACCESS_KEY_ID"],
        "AWS_SECRET_ACCESS_KEY": secret["AWS_SECRET_ACCESS_KEY"],
        "AWS_DEFAULT_REGION": secret["AWS_DEFAULT_REGION"],
    }
    return aws_credentials


def convert_files_to_lowercase(temp_dir: Path) -> None:
    logger.info("Converting file names to lowercase")
    for file in temp_dir.iterdir():
        file.rename(file.with_name(file.name.lower()))
    logger.info("File names converted to lowercase")


def sync_local_to_sonder_s3(
    *,
    temp_dir: Path,
    target_uri: str,
) -> None:
    logger.info(f"Syncing from {temp_dir} to {target_uri}")
    cmd_upload = ["aws", "s3", "sync", str(temp_dir), target_uri]
    subprocess.run(args=cmd_upload, check=True, capture_output=True)
    logger.info("Upload completed successfully")


def _get_private_key():
    secrets_manager = SecretsManager()
    encoded_private_key = secrets_manager.get_secret(os.environ["PRIVATE_KEY_SECRET_NAME"])

    private_key_decoded = base64.b64decode(encoded_private_key).decode()

    return private_key_decoded


def decrypt_files(temp_dir: Path) -> None:
    private_key = _get_private_key()
    gpg_handler = GpgEncryptionHandler()

    encrypted_files = list(temp_dir.glob("*.gpg"))
    for encrypted_file_name in encrypted_files:
        decrypted_file_name = Path(str(encrypted_file_name).replace(".gpg", ""))
        with open(encrypted_file_name, "rb") as efn:
            encrypted_content = efn.read()

        decrypted_content = gpg_handler.decrypt_data(encrypted_content, private_key)

        with open(decrypted_file_name, "w") as dfn:
            dfn.write(decrypted_content)

        if os.path.exists(encrypted_file_name):
            logger.info(f"Deleting encrypted file: {encrypted_file_name}")
            os.remove(encrypted_file_name)
        else:
            logger.error("The file does not exist")


def generate_source_uri(
    source_bucket: str,
    owner_id: str,
    source_prefix: str,
    report_date: date,
    date_format: str,
    is_supplementary_report: bool,
) -> str:
    if is_supplementary_report:
        source_prefix = generate_supplementary_source_prefix(owner_id, report_date, date_format)
    else:
        source_prefix = generate_fdf_source_prefix(
            owner_id, source_prefix, report_date, date_format
        )
    return f"s3://{source_bucket}/{source_prefix}"


def generate_supplementary_source_prefix(owner_id: str, report_date: date, date_format: str) -> str:
    return f"{owner_id}/dt={report_date.strftime(date_format)}"


def generate_fdf_source_prefix(
    owner_id: str, source_prefix: str, report_date: date, date_format: str
) -> str:
    return (
        f"owner_franchise_feed_extract/{owner_id}/"
        f"{source_prefix}/dt={report_date.strftime(date_format)}"
    )


def generate_target_uri(
    target_bucket: str, feed_name: str, report_date: date, is_supplementary_report: bool = False
) -> str:
    if is_supplementary_report:
        uri = f"s3://{target_bucket}/{generate_supplementary_target_prefix(feed_name, report_date)}"
    else:
        uri = f"s3://{target_bucket}/{generate_fdf_target_prefix(feed_name, report_date)}"

    return uri


def generate_fdf_target_prefix(feed_name: str, report_date: date) -> str:
    return f"{FDF_DESTINATION_PREFIX}/{feed_name}/{report_date.strftime('%Y-%m-%d')}"


def generate_supplementary_target_prefix(feed_name: str, report_date: date) -> str:
    return f"{SUPPLEMENTARY_DESTINATION_PREFIX}/{feed_name}/{report_date.strftime('%Y-%m-%d')}"


if __name__ == "__main__":
    sync_files()
