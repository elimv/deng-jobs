import pandas as pd
from dengbase.logger import logger

from python.iadb.utils import S3Location, pull_from_s3


def load_dataframe_from_file(input_filename: str) -> pd.DataFrame:
    """Read CSV data from file and convert columns appropriately.

    :param input_filename: Path to the CSV file to read
    :return: A pandas dataframe
    """
    logger.info("Reading local data file: %s", input_filename)
    performance_df = pd.read_csv(input_filename, parse_dates=["reporting_month"])
    return performance_df


def load_dataframe_from_s3(source: S3Location) -> pd.DataFrame:
    """Pull CSV data from S3 and convert columns appropriately.

    :param source: S3 location (bucket and key) of the source file
    :return: A pandas dataframe
    """
    logger.info("Reading remote data file from S3: bucket=%s; key=%s", source.bucket, source.key)
    performance_df = pull_from_s3(source)

    performance_df["report_date"] = pd.to_datetime(performance_df["reporting_month"])
    return performance_df
