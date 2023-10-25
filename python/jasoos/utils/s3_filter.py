from datetime import datetime
from typing import Dict


class JasoosS3Filter:
    def __init__(
        self,
        snowflake_latest_datetimes: Dict[str, datetime],
        snowpipe_cutoff_datetime: datetime,
        data_interval_end: datetime,
    ):
        self.snowflake_latest_datetimes = snowflake_latest_datetimes
        self.snowpipe_cutoff_datetime = snowpipe_cutoff_datetime
        self.data_interval_end = data_interval_end

    def is_s3_key_new(self, s3_key: str, s3_key_lastmodified: datetime) -> bool:
        reporter_topic = self._get_reporter_topic_from_s3_key(s3_key)
        if self._is_reporter_topic_event_new(
            reporter_topic=reporter_topic, event_s3_last_modified=s3_key_lastmodified
        ) or (
            s3_key_lastmodified >= self.snowflake_latest_datetimes[reporter_topic]
            and s3_key_lastmodified <= self.data_interval_end
        ):
            return True
        else:
            return False

    def _get_reporter_topic_from_s3_key(self, s3_key: str) -> str:
        reporter_topic = "/".join(s3_key.split("/")[0:2])
        return reporter_topic

    def _is_reporter_topic_event_new(
        self, reporter_topic: str, event_s3_last_modified: datetime
    ) -> bool:
        if (
            reporter_topic not in self.snowflake_latest_datetimes
            or event_s3_last_modified >= self.snowflake_latest_datetimes[reporter_topic]
        ):
            return True
        else:
            return False
