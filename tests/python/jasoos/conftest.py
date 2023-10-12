import moto
import pytest
import boto3
from datetime import datetime, timezone
import pytz
import random
import uuid
import json
from dataclasses import dataclass, field

rnd = random.Random()
rnd.seed("aBetterWayToStay")

CURRENT_DATETIME = datetime(2000, 12, 31, tzinfo=timezone.utc)


@dataclass
class JasoosEvent:
    event_dict: dict
    event_str: str = field(init=False)
    event_bytes: bytes = field(init=False)
    s3_key: str = field(init=False)

    def __post_init__(self):
        pass


@pytest.fixture(autouse=True)
def prepare_environment(monkeypatch):
    monkeypatch.setenv("SNOWFLAKE_ACCOUNT", "account")
    monkeypatch.setenv("SNOWFLAKE_USER", "user")
    monkeypatch.setenv("SNOWFLAKE_PASSWORD", "password")
    monkeypatch.setenv("SNOWFLAKE_SCHEMA", "schema")
    monkeypatch.setenv("SNOWFLAKE_ROLE", "role")
    monkeypatch.setenv("SNOWFLAKE_WAREHOUSE", "warehouse")
    monkeypatch.setenv("SNOWFLAKE_TABLE", "table")


@moto.mock_s3
@pytest.fixture
def mock_s3_client():
    return boto3.client("s3")


@pytest.fixture
def mock_source_bucket(mock_s3_client):
    mock_s3_client.create_bucket(Bucket="jasoos-main-production")
    return mock_s3_client


def event_dict_generator(message_id_generator, start_datetime: datetime, end_datetime: datetime):
    def message_id_generator():
        while True:
            yield uuid.UUID(int=rnd.getrandbits(128), version=4)

    for message_id in message_id_generator:
        event = {
            "messageId": f"{message_id}",
            "timestamp": rnd.randint(start_datetime.timestamp(), end_datetime.timestamp()),
            "topic": chr(rnd.randint(65, 90)),
            "reporter": chr(rnd.randint(65, 90)),
            "tags": {"some_tag": "some_tag_value"},
            "version": 1,
            "details": '{"some_details":"some_details_value"}',
        }
        yield event


@pytest.fixture
def populated_mock_source_bucket(mock_source_bucket, event_generator):
    pass
