import boto3
import click
import os
from datetime import datetime, timedelta
from dengbase.datadog_hook import DatadogHook

DATADOG_API_KEY = os.environ.get("DATA_ENG_DATADOG_API_KEY")
DATADOG_APP_KEY = os.environ.get("DATA_ENG_DATADOG_APP_KEY")


def get_last_updated_date(bucket_name, folder_name):
    # Create a Boto3 S3 client
    s3_client = boto3.client("s3")

    # List objects in the specified bucket and folder
    response = s3_client.list_objects_v2(Bucket=bucket_name, Prefix=folder_name)

    # Check if any objects were found
    if "Contents" in response:
        # Sort the objects by their last modified date in descending order
        objects = sorted(response["Contents"], key=lambda obj: obj["LastModified"], reverse=True)

        # Get the last modified date of the first object (most recently modified)
        last_updated_date = objects[0]["LastModified"].date()

        print(f"The last updated date is: {last_updated_date}")

        return last_updated_date

    else:
        print("No objects found in the specified bucket and folder")
        return None


@click.command()
@click.option("--bucket_name", required=True, help="The S3 bucket name")
@click.option("--folder_name", required=True, help="The S3 folder name")
@click.option(
    "--max_days", required=True, help="The maximum number of days allowed for missing files"
)
def main(bucket_name, folder_name, max_days):
    # Get the last updated date
    last_updated_date = get_last_updated_date(bucket_name, folder_name)

    # Print the result
    print(f"The last updated date is: {last_updated_date}")

    # Calculate the maximum allowed date
    max_allowed_date = datetime.now().date() - timedelta(days=int(max_days))

    # Print the result
    print(f"The threshold date is: {max_allowed_date}")

    datadog_hook = DatadogHook(api_key=DATADOG_API_KEY, app_key=DATADOG_APP_KEY)

    # Check if the last updated date is older than the maximum allowed date
    if last_updated_date < max_allowed_date:
        # Send a failure event to Datadog
        title = "SFTP File Monitoring Failure"
        text = f"The file in {folder_name} was last updated on {last_updated_date}."
        tags = ["sftp_file_monitoring", f"{folder_name}"]
        datadog_hook.send_event(title=title, description=text, tags=tags, alert_type="error")
    else:
        print(f"The last updated date is: {last_updated_date}")


if __name__ == "__main__":
    main()
