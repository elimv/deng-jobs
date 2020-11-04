import click
import os
from botocore.credentials import ReadOnlyCredentials
from dengbase.aws.aws_hook import AwsHook

from python.iadb.constants import Constants
from python.iadb.utils import S3Location, get_sonder_snowflake_connection


def get_source() -> S3Location:
    """Get the location of the source file from S3 (i.e. the augmented data)
    The source is a CSV file of Sonder building-bed-sleep-level performance
    augmented with third-party data and other building features.
    """
    source = S3Location(
        bucket=os.environ["S3_BUCKET"],
        key=Constants.sonder_combined_building_with_features_s3_key,
    )
    return source


@click.command()
def main():
    source = get_source()

    _upload_s3_csv_to_snowflake(source)


def get_aws_credentials() -> ReadOnlyCredentials:
    aws_hook = AwsHook()
    aws_credentials = aws_hook.get_credentials(region_name="us-east-1")
    return aws_credentials


def _upload_s3_csv_to_snowflake(source: S3Location) -> None:
    sonder_snowflake = get_sonder_snowflake_connection()
    aws_credentials = get_aws_credentials()
    table_schema = {
        "database": os.environ["INVESTMENT_ANALYSIS_DATABASE"],
        "schema": "ia_forecasting",
        "tablename": "sonder_forecasting",
    }

    sonder_snowflake.load_csv_from_s3(
        table_schema=table_schema,
        s3_bucket=source.bucket,
        s3_key=source.key,
        aws_key_id=aws_credentials.access_key,
        aws_secret_key=aws_credentials.secret_key,
        aws_session_token=aws_credentials.token,
    )


if __name__ == "__main__":
    main()
