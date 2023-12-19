import boto3
from datetime import datetime, timedelta


def get_last_updated_datetime(bucket_name, folder_name, max_days):
    # Create a Boto3 S3 client
    s3_client = boto3.client("s3")

    # List objects in the specified bucket and folder
    response = s3_client.list_objects_v2(Bucket=bucket_name, Prefix=folder_name)

    # Check if any objects were found
    if "Contents" in response:
        # Sort the objects by their last modified date in descending order
        objects = sorted(response["Contents"], key=lambda obj: obj["LastModified"], reverse=True)

        # Get the last modified date of the first object (most recently modified)
        last_updated_datetime = objects[0]["LastModified"]

        # Calculate the maximum allowed date
        max_allowed_datetime = datetime.now() - timedelta(days=max_days)

        # Check if the last updated date is older than the maximum allowed date
        if last_updated_datetime < max_allowed_datetime:
            raise ValueError(f"The last updated date and time is older than {max_days} days")

        return last_updated_datetime

    else:
        return None


# Specify the S3 bucket name, folder name, and maximum number of days
bucket_name = "sonder-saddlecreek-sftp-production"
folder_name = "archive/saddlecreek_outbound_shipment_report"
max_days = 1

try:
    # Get the last updated date and time
    last_updated_datetime = get_last_updated_datetime(bucket_name, folder_name, max_days)

    # Print the result
    print(f"The last updated datetime is: {last_updated_datetime}")

except ValueError as e:
    print(str(e))
