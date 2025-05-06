import boto3
import json
import logging
from botocore.exceptions import NoCredentialsError, PartialCredentialsError
from dengbase.aws.secrets_manager import SecretsManager
from dengbase.logger import logger

logger.setLevel(logging.INFO)
# Create a session using default AWS credentials and region
s3 = boto3.client("s3")

# S3 bucket name
bucket_name = "mi-mdp-external-bucket-prod"
MARRIOTT_ACCESS_TOKEN_SECRET_NAME = "prod/aws/marriott"
fdf_prefix = "owner_franchise_feed_extract/001ap000002eOFNAA2"
supplementary_prefix = "sonder"


def _get_marriott_auth_secret() -> tuple[str, str, str]:
    secrets_manager = SecretsManager()
    secret = json.loads(secrets_manager.get_secret(MARRIOTT_ACCESS_TOKEN_SECRET_NAME))
    token_name = secret["AWS_ACCESS_KEY_ID"]
    token_value = secret["AWS_SECRET_ACCESS_KEY"]
    env = secret["ENVIRONMENT"]
    return token_name, token_value, env


def test_s3_connection():
    aws_access_key_id, aws_secret_access_key, env = _get_marriott_auth_secret()
    logger.info(f"env {env}")
    logger.info(f"bucket_name {bucket_name}")
    s3 = boto3.client(
        "s3",
        aws_access_key_id=aws_access_key_id,
        aws_secret_access_key=aws_secret_access_key,
        region_name="us-east-1",
    )
    try:
        logger.info(f"fdf_prefix {fdf_prefix}")
        response = s3.list_objects_v2(Bucket=bucket_name, Prefix=fdf_prefix)

        # Check if the bucket contains objects
        if "Contents" in response:
            for obj in response["Contents"]:
                logger.info(f"Object Key: {obj['Key']} | Last Modified: {obj['LastModified']}")
        else:
            logger.info(f"No objects found in the bucket {bucket_name}.")

        logger.info(f"supplementary_prefix {supplementary_prefix}")
        response = s3.list_objects_v2(Bucket=bucket_name, Prefix=supplementary_prefix)

        # Check if the bucket contains objects
        if "Contents" in response:
            for obj in response["Contents"]:
                logger.info(f"Object Key: {obj['Key']} | Last Modified: {obj['LastModified']}")
        else:
            logger.info(f"No objects found in the bucket {bucket_name}.")

    except NoCredentialsError:
        logger.info("No AWS credentials found. Please provide valid credentials.")
    except PartialCredentialsError:
        logger.info("Incomplete AWS credentials found. Please check your access/secret key.")
    except Exception as e:
        logger.info(f"An error occurred: {e}")


if __name__ == "__main__":
    test_s3_connection()
