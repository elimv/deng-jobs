import boto3
import click
import os
from datetime import datetime, timedelta
from dengbase.datadog_hook import DatadogHook
from typing import Optional


@click.command()
@click.option("--bucket", required=True, help="The S3 bucket name")
@click.option("--prefix", required=True, help="The S3 prefix")
@click.option(
    "--max_days",
    required=True,
    type=int,
    help="The maximum number of days allowed for missing files",
)
def main(bucket: str, prefix: str, max_days: int):

    # Calculate the maximum allowed date
    max_allowed_date = datetime.now() - timedelta(days=max_days)

    # Get the last updated date
    last_updated_date = get_last_updated_date(bucket, prefix, max_allowed_date)

    DATADOG_API_KEY = os.environ.get("DATA_ENG_DATADOG_API_KEY")
    DATADOG_APP_KEY = os.environ.get("DATA_ENG_DATADOG_APP_KEY")

    # Create a Datadog hook
    datadog_hook = DatadogHook(api_key=DATADOG_API_KEY, app_key=DATADOG_APP_KEY)

    # Check if the last updated date is older than the maximum allowed date
    if last_updated_date is None:
        # Send a failure event to Datadog
        title = "S3 File Monitoring Failure"
        text = f"The file in {prefix} has not been updated in last {max_days} days."
        tags = ["project:s3_file_monitoring", f"bucket:{bucket}", f"prefix:{prefix}"]
        datadog_hook.send_event(title=title, description=text, tags=tags, alert_type="error")
        print(text)
    else:
        print(f"The file in {prefix} was last updated on {last_updated_date}.")


def get_last_updated_date(
    bucket: str, prefix: str, max_allowed_date: datetime
) -> Optional[datetime]:

    # Create a Boto3 S3 client
    s3_client = boto3.client("s3")

    s3_paginator = s3_client.get_paginator("list_objects_v2")
    s3_iterator = s3_paginator.paginate(Bucket=bucket, Prefix=prefix)

    try:
        last_updated_date = max(
            s3_iterator.search(
                f"Contents[?to_string(LastModified)>='\"{max_allowed_date}\"'].LastModified"
            )
        )
    except ValueError:
        # Handle the case where the filter does not return any value
        return None

    return last_updated_date


if __name__ == "__main__":
    main()
