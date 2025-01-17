import boto3
import pytz
from botocore.exceptions import ClientError
from datetime import datetime
from dengbase.logger import logger
from enum import Enum
from typing import Dict, Optional


class IngestionStatus(Enum):
    SUCCESS = "SUCCESS"
    FAILURE = "FAILURE"


class IngestionTag:
    """
    Represents the ingestion status tag for an S3 object
    """

    def __init__(self, status: IngestionStatus, timestamp: datetime, reason: Optional[str] = None):
        self.status = status
        self.timestamp = timestamp
        self.reason = reason

    def to_dict(self) -> Dict[str, str]:
        """Convert tag to format expected by S3 API"""
        tags = {"IngestionStatus": self.status.value, "LastUpdated": self.timestamp.isoformat()}
        if self.reason:
            tags["FailureReason"] = self.reason
        return tags


class S3ObjectTagger:
    """
    Handles tagging operations for S3 objects
    """

    def __init__(self, s3_client: boto3.client = None, bucket: str = None, key: str = None):
        self.s3_client = s3_client
        self.bucket = bucket
        self.key = key

    def _delete_existing_tags(self) -> None:
        """
        Explicitly delete all existing tags on an S3 object
        """
        try:
            self.s3_client.delete_object_tagging(Bucket=self.bucket, Key=self.key)
            logger.debug(f"Deleted existing tags for s3://{self.bucket}/{self.key}")
        except ClientError as e:
            logger.error(f"Error deleting tags for s3://{self.bucket}/{self.key}: {str(e)}")
            raise

    def _set_tags(self, tags: Dict[str, str]) -> None:
        """
        Set new tags on an S3 object after deleting any existing tags.
        """
        try:
            self._delete_existing_tags()

            tag_set = [{"Key": k, "Value": v} for k, v in tags.items()]
            self.s3_client.put_object_tagging(
                Bucket=self.bucket, Key=self.key, Tagging={"TagSet": tag_set}
            )
            logger.debug(f"Set new tags for s3://{self.bucket}/{self.key}")
        except ClientError as e:
            logger.error(f"Error setting tags for s3://{self.bucket}/{self.key}: {str(e)}")
            raise

    def tag_success(self) -> None:
        """
        Tag an object as successfully ingested
        """
        tag = IngestionTag(status=IngestionStatus.SUCCESS, timestamp=datetime.now(pytz.UTC))
        self._set_tags(tag.to_dict())
        logger.info(f"Tagged s3://{self.bucket}/{self.key} as successfully ingested")

    def tag_failure(self, reason: str) -> None:
        """
        Tag an object as failed ingestion
        """
        tag = IngestionTag(
            status=IngestionStatus.FAILURE, timestamp=datetime.now(pytz.UTC), reason=reason
        )
        self._set_tags(tag.to_dict())
        logger.error(f"Tagged s3://{self.bucket}/{self.key} as failed ingestion: {reason}")
