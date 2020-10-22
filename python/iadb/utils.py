import io
from typing import NamedTuple

import pandas as pd
from dengbase.aws.s3_hook import S3Hook


class S3Location(NamedTuple):
    bucket: str
    key: str


def pull_from_s3(source: S3Location) -> pd.DataFrame:
    buffer = io.BytesIO()
    s3 = S3Hook()
    s3.download_file(bucket_name=source.bucket, key=source.key, download_file=buffer)
    csv_string = buffer.read().decode("utf-8")
    df = pd.read_csv(csv_string)
    return df


def push_to_s3(prepared_units_df: pd.DataFrame, destination: S3Location):
    csv_string = prepared_units_df.to_csv(index=False)
    s3 = S3Hook()
    s3.load_string(
        csv_string,
        key=destination.key,
        bucket_name=destination.bucket,
    )
