from datetime import date, datetime, timedelta
from typing import Dict


class JasoosS3Filter:
    def __init__(
        self,
        snowflake_latest_datetimes: Dict[str, datetime],
        data_interval_end: datetime,
        ignore_data_before_date: date,
    ):
        self.snowflake_latest_datetimes = snowflake_latest_datetimes
        self.data_interval_end = data_interval_end
        self.ignore_data_before_date = ignore_data_before_date

    def is_s3_key_new(self, s3_key: str, s3_key_lastmodified: datetime) -> bool:
        reporter_topic = self._get_reporter_topic_from_s3_key(s3_key)
        # ignore s3 objects that are landing in bucket while the job is running
        # due to the nature of paging in S3
        if s3_key_lastmodified > self.data_interval_end:
            return False
        if reporter_topic not in self.snowflake_latest_datetimes:
            return True
        latest_previously_processed_datetime = self.snowflake_latest_datetimes[reporter_topic]
        return s3_key_lastmodified >= latest_previously_processed_datetime

    def is_date_prefix_new(self, reporter_topic: str, date_prefix: str) -> bool:
        latest_date_prefix = self._infer_reporter_topic_latest_date_prefix(reporter_topic)
        return datetime.strptime(date_prefix, "%Y-%m-%d").date() >= latest_date_prefix

    def _infer_reporter_topic_latest_date_prefix(self, reporter_topic: str) -> date:
        latest_previously_processed_datetime = self.snowflake_latest_datetimes.get(reporter_topic)
        if latest_previously_processed_datetime is None:
            latest_previously_processed_datetime = self.ignore_data_before_date
        else:
            # We dial back the latest previously processed datetime by 1 hour out of caution to
            # account for a potential micro time gap between the process that generates the S3
            # prefix and the actual placement of the S3 object into the bucket which could cause the
            # date of the prefix to be 1 day behind the the date of the S3 object if this happens
            # right around midnight UTC. This causes some excess re-scanning of date prefixes, but
            # it is not significant.
            latest_previously_processed_datetime = latest_previously_processed_datetime - timedelta(
                hours=1
            )
        return latest_previously_processed_datetime.date()

    def _get_reporter_topic_from_s3_key(self, s3_key: str) -> str:
        reporter_topic = "/".join(s3_key.split("/")[0:2])
        return reporter_topic
