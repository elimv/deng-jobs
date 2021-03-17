import click
import io
import os
import pandas as pd
from datetime import datetime
from dengbase.aws.s3_hook import S3Hook
from dengbase.logger import logger

from python.iadb import utils

BASE_S3_KEY_PREFIX = "investment_analyst_database/hotel_forecasting/smith_travel_research/census"
NEW_FILE_S3_KEY_PREFIX = f"{BASE_S3_KEY_PREFIX}/raw_data/new"
DONE_FILE_S3_KEY_PREFIX = f"{BASE_S3_KEY_PREFIX}/raw_data/done"
EXTRACTED_FILE_S3_KEY_PREFIX = f"{BASE_S3_KEY_PREFIX}/csv_extract"


def mark_file_as_done(filename: str) -> None:
    s3_hook = S3Hook()
    source_s3_key = f"{NEW_FILE_S3_KEY_PREFIX}/{filename}"
    destination_s3_key = f"{DONE_FILE_S3_KEY_PREFIX}/{filename}"
    bucket = os.environ["S3_BUCKET"]
    s3_hook.copy(
        source_bucket_name=bucket,
        dest_bucket_name=bucket,
        source_bucket_key=source_s3_key,
        dest_bucket_key=destination_s3_key,
    )
    s3_hook.delete_objects(bucket=bucket, keys=[source_s3_key])


@click.command()
def main():
    filename = "Pipeline_Existing_UnderRenovation_Database_US_August_2020.xlsx"

    census_data = read_census_data(filename)
    extracted_data = format_census_data(census_data)

    upload_results_to_s3(extracted_data)
    mark_file_as_done(filename)


def format_census_data(census_data):
    extracted_data = census_data.copy(deep=True)
    extracted_data["report_date"] = datetime(year=2020, month=8, day=1)
    extracted_data["createdon"] = datetime.utcnow()
    return extracted_data


def read_census_data(filename):
    s3_hook = S3Hook()
    buffer = io.BytesIO()
    s3_key = f"{NEW_FILE_S3_KEY_PREFIX}/{filename}"
    s3_hook.download_file(bucket_name=os.environ["S3_BUCKET"], key=s3_key, download_file=buffer)
    census_data = pd.read_excel(buffer, sheet_name="Existing", engine="openpyxl")
    return census_data


def upload_results_to_s3(extracted_data):
    # Push prepared unit performance data to S3
    destination = utils.S3Location(
        bucket=os.environ["S3_BUCKET"],
        key=f"{EXTRACTED_FILE_S3_KEY_PREFIX}/"
        f"Pipeline_Existing_UnderRenovation_Database_US_August_2020.csv",
    )
    logger.info(
        "Writing output datafile to S3: bucket=%s; key=%s", destination.bucket, destination.key
    )
    utils.push_to_s3(extracted_data, destination)
