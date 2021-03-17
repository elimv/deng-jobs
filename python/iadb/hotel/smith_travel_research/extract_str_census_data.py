import click
import os
import pandas as pd
from datetime import datetime
from dengbase.logger import logger

from python.iadb import utils


@click.command()
def main():
    utc_datetime = datetime.utcnow()
    extracted_data = pd.DataFrame(
        data={"report_date": [datetime(year=2020, month=8, day=1)], "createdon": [utc_datetime]}
    )
    upload_results_to_s3(extracted_data)


def upload_results_to_s3(extracted_data):
    # Push prepared unit performance data to S3
    destination = utils.S3Location(
        bucket=os.environ["S3_BUCKET"],
        key="investment_analyst_database/hotel_forecasting/smith_travel_research/"
        "census/csv_extract/Pipeline_Existing_UnderRenovation_Database_US_August_2020.csv",
    )
    logger.info(
        "Writing output datafile to S3: bucket=%s; key=%s", destination.bucket, destination.key
    )
    utils.push_to_s3(extracted_data, destination)
