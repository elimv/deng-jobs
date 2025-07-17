import boto3
import json
import os
from dengbase.aws.secrets_manager import SecretsManager
from functools import lru_cache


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


@lru_cache
def get_s3_client():
    return boto3.client("s3")
