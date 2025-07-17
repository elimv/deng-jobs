import boto3
import click
import os
from botocore.exceptions import NoCredentialsError, PartialCredentialsError
from dengbase.logger import logger

from python.bluesky import get_marriott_fdf_aws_credentials_from_env


@click.command()
@click.option("--source-bucket", required=True, help="Marriott source S3 bucket")
@click.option(
    "--source-prefix",
    default=None,
    help="S3 prefix name to use",
)
def list_marriott_s3_files(source_bucket: str, source_prefix: str):
    aws_credentials = get_marriott_fdf_aws_credentials_from_env()
    env = os.environ.copy()
    env.update(aws_credentials)
    s3_client = boto3.client(
        "s3",
        aws_access_key_id=aws_credentials["AWS_ACCESS_KEY_ID"],
        aws_secret_access_key=aws_credentials["AWS_SECRET_ACCESS_KEY"],
        region_name=aws_credentials["AWS_DEFAULT_REGION"],
    )
    try:
        response = s3_client.list_objects_v2(Bucket=source_bucket, Prefix=source_prefix)

        if "Contents" in response:
            for obj in response["Contents"]:
                logger.info(
                    f"Object Key: {obj['Key']} | Last Modified: {obj['LastModified']} "
                    f"| Size: {obj['Size']} | Etag: {obj['ETag']}"
                )
        else:
            logger.info(f"No objects found at {source_bucket}/{source_prefix}.")
    except NoCredentialsError:
        logger.info("No AWS credentials found. Please provide valid credentials.")
    except PartialCredentialsError:
        logger.info("Incomplete AWS credentials found. Please check your access/secret key.")
    except Exception as e:
        logger.info(f"An error occurred: {e}")


if __name__ == "__main__":
    list_marriott_s3_files()
