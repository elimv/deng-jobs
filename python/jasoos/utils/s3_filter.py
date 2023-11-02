from datetime import date, datetime, timedelta
from typing import Dict


class JasoosS3Filter:
    def __init__(
        self,
        snowflake_latest_datetimes: Dict[str, datetime],
        data_interval_end: datetime,
        data_cutoff_date: date,
    ):
        self.snowflake_latest_datetimes = snowflake_latest_datetimes
        self.data_interval_end = data_interval_end
        self.data_cutoff_date = data_cutoff_date

    def is_s3_key_new(self, s3_key: str, s3_key_lastmodified: datetime) -> bool:
        reporter_topic = self._get_reporter_topic_from_s3_key(s3_key)
        if (
            # ignore s3 objects that are landing in bucket while the job is running
            # due to the nature of paging in S3
            s3_key_lastmodified <= self.data_interval_end
            and (
                reporter_topic not in self.snowflake_latest_datetimes
                or s3_key_lastmodified >= self.snowflake_latest_datetimes[reporter_topic]
            )
        ):
            return True
        else:
            return False

    def is_date_prefix_new(self, reporter_topic: str, date: str) -> bool:
        latest_date_prefix = self._infer_reporter_topic_latest_date_prefix(reporter_topic)
        if datetime.strptime(date, "%Y-%m-%d").date() >= latest_date_prefix:
            return True
        return False

    def _infer_reporter_topic_latest_date_prefix(self, reporter_topic: str) -> date:
        latest_datetime = self.snowflake_latest_datetimes.get(reporter_topic)
        if not latest_datetime:
            latest_datetime = self.data_cutoff_date
        else:
            latest_datetime = latest_datetime - timedelta(hours=1)
        return latest_datetime.date()

    def _get_reporter_topic_from_s3_key(self, s3_key: str) -> str:
        # the version of the topic is part of the topic prefix
        reporter_topic = "/".join(s3_key.split("/")[0:2])
        return reporter_topic
