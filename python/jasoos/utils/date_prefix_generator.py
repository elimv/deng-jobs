from typing import Dict, List
import datetime


class DatePrefixGenerator:
    def __init__(
        self,
        reporters_topics_dates_s3: Dict[str, List],
        reporters_topics_ingested_latest_datetimes: Dict[str, datetime.datetime],
        snowpipe_cutoff_datetime: datetime.datetime,
    ):
        self.reporters_topics_dates_s3 = reporters_topics_dates_s3
        self.reporters_topics_ingested_latest_datetimes = reporters_topics_ingested_latest_datetimes
        self.snowpipe_cutoff_datetime = snowpipe_cutoff_datetime

    def generate_reporter_topic_searchable_date_range(self, reporter_topic: str) -> List[str]:
        s3_dates = [
            datetime.datetime.strptime(date, "%Y-%m-%d").date()
            for date in self.reporters_topics_dates_s3[reporter_topic]
        ]

        topic_last_ingestion_datetime = self.reporters_topics_ingested_latest_datetimes.get(
            reporter_topic, self.snowpipe_cutoff_datetime
        )

        if not topic_last_ingestion_datetime:
            topic_last_ingestion_datetime = self.snowpipe_cutoff_datetime

        topic_last_ingestion_date = topic_last_ingestion_datetime.date()

        s3_date_prefixes_before_last_ingestion = [
            date for date in s3_dates if date < topic_last_ingestion_date
        ]
        s3_date_prefixes_before_last_ingestion.sort()

        s3_date_prefixes_at_and_after_last_ingestion = [
            date for date in s3_dates if date >= topic_last_ingestion_date
        ]

        # Grab one date before the last because the latency between the prefix generation and object
        # being created in S3 makes it possible that the file might end up in a date prefix one
        # day after it's actual timestamp if this happens right before midnight
        searchable_dates = []
        if s3_date_prefixes_before_last_ingestion:
            searchable_dates.append(s3_date_prefixes_before_last_ingestion[-1])
        searchable_dates.extend(s3_date_prefixes_at_and_after_last_ingestion)

        searchable_dates_strings = [date.strftime("%Y-%m-%d") for date in searchable_dates]

        return searchable_dates_strings
