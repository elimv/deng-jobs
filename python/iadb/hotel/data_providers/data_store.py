import io
import os
import re
from dengbase.aws.s3_hook import S3Hook
from dengbase.logger import logger
from typing import List

from python.iadb.utils import S3Location


class HotelDataStore:
    def __init__(self, base_s3_key: str):
        self.base_s3_key = base_s3_key
        self.s3_bucket = os.environ["S3_BUCKET"]
        self.s3 = S3Hook()

    def read_from_s3(self, source: S3Location) -> io.BytesIO:
        buffer = io.BytesIO()
        self.s3.download_file(bucket_name=source.bucket, key=source.key, download_file=buffer)

        # Rewind the buffer and read the contents
        buffer.seek(0)
        return buffer

    def latest_s3_upload_keys(self, file_names: List[str]) -> List[S3Location]:
        s3_raw_data_folder_pattern = re.compile(
            re.escape(self.base_s3_key) + r"/raw_data/\d{4}-\d{2}"
        )

        s3_keys = self.s3.list_keys(bucket_name=self.s3_bucket, prefix=self.base_s3_key)
        folder_keys = [
            os.path.dirname(key) for key in s3_keys if s3_raw_data_folder_pattern.match(key)
        ]

        if not len(folder_keys):
            raise FileNotFoundError(
                f"Could not find any hotel data reports with names in "
                f"'{self.base_s3_key}/raw_data/'! Looked for date-specific "
                f"sub-folders (format YYYY-MM) with files in {file_names!r}"
            )

        most_recent_upload_folder = max(folder_keys)
        locations = []
        for file_name in file_names:
            key = os.path.join(most_recent_upload_folder, file_name)
            if key not in s3_keys:
                folder_name = os.path.basename(most_recent_upload_folder)
                raise FileNotFoundError(
                    f"Most recent data upload '{folder_name}' is missing file '{file_name}'!"
                )
            location = S3Location(bucket=self.s3_bucket, key=key)
            locations.append(location)

        logger.info(f"Found latest s3 upload {[str(loc) for loc in locations]}")
        return locations
