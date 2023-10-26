from datetime import datetime
from typing import Dict


class JasoosS3Filter:
    def __init__(
        self,
        snowflake_latest_datetimes: Dict[str, datetime],
        data_interval_end: datetime,
    ):
        self.snowflake_latest_datetimes = snowflake_latest_datetimes
        self.data_interval_end = data_interval_end

    def is_s3_key_new(self, s3_key: str, s3_key_lastmodified: datetime) -> bool:
        reporter_topic = self._get_reporter_topic_from_s3_key(s3_key)
        if (
            # required due to objects appearing during paging of the prefix
            s3_key_lastmodified <= self.data_interval_end
            and (
                reporter_topic not in self.snowflake_latest_datetimes
                or s3_key_lastmodified >= self.snowflake_latest_datetimes[reporter_topic]
            )
        ):
            return True
        else:
            return False

    def _get_reporter_topic_from_s3_key(self, s3_key: str) -> str:
        reporter_topic = "/".join(s3_key.split("/")[0:2])
        return reporter_topic
