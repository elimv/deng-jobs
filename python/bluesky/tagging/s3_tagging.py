import boto3
import pytz
from botocore.exceptions import ClientError
from datetime import datetime
from dengbase.logger import logger
from enum import Enum
from typing import Dict, Optional


class ValidationStatus(Enum):
    SUCCESS = "SUCCESS"
    FAILURE = "FAILURE"


class IngestionStatus(Enum):
    SUCCESS = "SUCCESS"
    FAILURE = "FAILURE"


class ValidationTag:
    """
    Represents the validation status tag for an S3 object
    """

    def __init__(self, status: ValidationStatus, timestamp: datetime, reason: Optional[str] = None):
        self.status = status
        self.timestamp = timestamp
        self.reason = reason

    def to_dict(self) -> Dict[str, str]:
        """Convert tag to format expected by S3 API"""
        tags = {
            "ValidationStatus": self.status.value,
            "ValidationUpdated": self.timestamp.isoformat(),
        }
        if self.reason:
            tags["ValidationFailureReason"] = self.reason
        return tags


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
        tags = {
            "IngestionStatus": self.status.value,
            "IngestionUpdated": self.timestamp.isoformat(),
        }
        if self.reason:
            tags["IngestionFailureReason"] = self.reason
        return tags


class S3ObjectTagger:
    """
    Handles tagging operations for S3 objects
    """

    def __init__(self, s3_client: boto3.client, bucket: str, key: str):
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

    def _get_existing_tags(self) -> Dict[str, str]:
        """
        Get existing tags on an S3 object
        """
        try:
            response = self.s3_client.get_object_tagging(Bucket=self.bucket, Key=self.key)
            return {tag["Key"]: tag["Value"] for tag in response.get("TagSet", [])}
        except ClientError as e:
            if e.response["Error"]["Code"] == "NoSuchTagSet":
                return {}
            logger.error(f"Error getting tags for s3://{self.bucket}/{self.key}: {str(e)}")
            raise

    def _merge_tags(self, new_tags: Dict[str, str]) -> None:
        """
        Merge new tags with existing tags on an S3 object
        """
        try:
            existing_tags = self._get_existing_tags()
            existing_tags.update(new_tags)

            tag_set = [{"Key": k, "Value": v} for k, v in existing_tags.items()]
            self.s3_client.put_object_tagging(
                Bucket=self.bucket, Key=self.key, Tagging={"TagSet": tag_set}
            )
            logger.debug(f"Merged tags for s3://{self.bucket}/{self.key}")
        except ClientError as e:
            logger.error(f"Error setting tags for s3://{self.bucket}/{self.key}: {str(e)}")
            raise

    def tag_validation_success(self) -> None:
        """
        Tag an object as successfully validated
        """
        tag = ValidationTag(status=ValidationStatus.SUCCESS, timestamp=datetime.now(pytz.UTC))
        self._merge_tags(tag.to_dict())
        logger.info(f"Tagged s3://{self.bucket}/{self.key} as successfully validated")

    def tag_validation_failure(self, reason: Optional[str]) -> None:
        """
        Tag an object as failed validation
        """
        tag = ValidationTag(
            status=ValidationStatus.FAILURE, timestamp=datetime.now(pytz.UTC), reason=reason
        )
        self._merge_tags(tag.to_dict())
        logger.error(f"Tagged s3://{self.bucket}/{self.key} as failed validation: {reason}")

    def tag_ingestion_success(self) -> None:
        """
        Tag an object as successfully ingested
        """
        tag = IngestionTag(status=IngestionStatus.SUCCESS, timestamp=datetime.now(pytz.UTC))
        self._merge_tags(tag.to_dict())
        logger.info(f"Tagged s3://{self.bucket}/{self.key} as successfully ingested")

    def tag_ingestion_failure(self, reason: Optional[str]) -> None:
        """
        Tag an object as failed ingestion
        """
        tag = IngestionTag(
            status=IngestionStatus.FAILURE, timestamp=datetime.now(pytz.UTC), reason=reason
        )
        self._merge_tags(tag.to_dict())
        logger.error(f"Tagged s3://{self.bucket}/{self.key} as failed ingestion: {reason}")

    def tag_success(self) -> None:
        """
        Tag an object as successfully ingested (backward compatibility)
        """
        self.tag_ingestion_success()

    def tag_failure(self, reason: Optional[str]) -> None:
        """
        Tag an object as failed ingestion (backward compatibility)
        """
        self.tag_ingestion_failure(reason)
