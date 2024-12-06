from dataclasses import dataclass, field

import aiobotocore
import aiobotocore.awsrequest
import aiobotocore.endpoint
import aiohttp
import boto3
import botocore
import json
import moto
import pytest
import random
import uuid
from datetime import datetime
from dengbase.datadog_hook import DatadogHook
from typing import Callable, List
from unittest.mock import MagicMock


@dataclass
class JasoosEvent:
    event_dict: dict
    timestamp: int = field(init=False)
    message_id: str = field(init=False)
    reporter: str = field(init=False)
    topic: str = field(init=False)
    date_prefix: str = field(init=False)
    event_str: str = field(init=False)
    event_bytes: bytes = field(init=False)
    s3_key: str = field(init=False)
    s3_last_modified: datetime = field(init=False)
    version: int = field(init=False)

    def __post_init__(self):
        # The job is concerned with LastModified S3 property, not the event timestamp
        # Since we generate event dicts with the event's timestamp, we swap the timestamp
        # with the LastModified field and adjust the timestamp to be 2 seconds earlier to simulate
        # real world
        self.timestamp = self.event_dict["timestamp"] - 2
        self.s3_last_modified = datetime.fromtimestamp(self.event_dict["timestamp"])

        self.message_id = self.event_dict["messageId"]
        self.reporter = self.event_dict["reporter"]
        self.topic = self.event_dict["topic"]
        self.event_str = json.dumps(self.event_dict)
        self.event_bytes = bytes(self.event_str, "utf8")
        self.date_prefix = str(self.s3_last_modified.date())
        self.version = self.event_dict["version"]
        self.s3_key = (
            f"{self.reporter}/{self.topic}-{self.version}/{self.date_prefix}/{self.message_id}"
        )


class MockAWSResponse(aiobotocore.awsrequest.AioAWSResponse):
    def __init__(self, response: botocore.awsrequest.AWSResponse):
        self._moto_response = response
        self.status_code = response.status_code
        self.raw = MockHttpClientResponse(response)

    async def _content_prop(self) -> bytes:
        return self._moto_response.content

    async def _text_prop(self) -> str:
        return self._moto_response.text


class MockHttpClientResponse(aiohttp.client_reqrep.ClientResponse):
    def __init__(self, response: botocore.awsrequest.AWSResponse):
        async def read(self) -> bytes:
            return response.content

        self.content = MagicMock(aiohttp.StreamReader)
        self.content.read = read
        self.response = response

    @property
    def raw_headers(self) -> aiohttp.typedefs.RawHeaders:
        # Return the headers encoded the way that aiobotocore expects them
        return {
            k.encode("utf-8"): str(v).encode("utf-8") for k, v in self.response.headers.items()
        }.items()


@pytest.fixture(autouse=True)
def patch_datadog(mocker):
    mocker.patch.object(DatadogHook, "send_metric")


@pytest.fixture(scope="function")
def random_seed():
    rnd = random.Random()
    rnd.seed("aBetterWayToStay")
    return rnd


@pytest.fixture
def bucket_name():
    yield "jasoos-main-production"


@pytest.fixture(scope="function")
def patch_aiobotocore(request):
    def factory(original: Callable) -> Callable:
        def patched_convert_to_response_dict(
            http_response: botocore.awsrequest.AWSResponse,
            operation_model: botocore.model.OperationModel,
        ):
            return original(MockAWSResponse(http_response), operation_model)

        return patched_convert_to_response_dict

    original_function = aiobotocore.endpoint.convert_to_response_dict

    aiobotocore.endpoint.convert_to_response_dict = factory(
        aiobotocore.endpoint.convert_to_response_dict
    )

    def restore_original():
        aiobotocore.endpoint.convert_to_response_dict = original_function

    request.addfinalizer(restore_original)


@moto.mock_aws
@pytest.fixture
def mock_s3_resource() -> boto3.resources.base.ServiceResource:
    yield boto3.resource("s3")


@moto.mock_aws
@pytest.fixture
def mock_s3_client() -> boto3.resources.base.ServiceResource:
    yield boto3.client("s3")


@pytest.fixture
def mock_s3s_bucket(
    set_aws_environment_variables, patch_aiobotocore, bucket_name
) -> boto3.resources.base.ServiceResource:
    with moto.mock_aws():
        s3_resource = boto3.resource("s3")
        s3_client = boto3.client("s3")
        s3_client.create_bucket(Bucket=bucket_name)
        yield s3_resource.Bucket(bucket_name)


def event_dict_generator(start_datetime: datetime, end_datetime: datetime, rnd: random.Random):
    def message_id_generator():
        while True:
            yield uuid.UUID(int=rnd.getrandbits(128), version=4)

    for idx, message_id in enumerate(message_id_generator()):
        if idx == 0:
            timestamp = start_datetime.timestamp()
        elif idx == 1:
            timestamp = end_datetime.timestamp()
        else:
            timestamp = rnd.randint(start_datetime.timestamp(), end_datetime.timestamp())
        event = {
            "messageId": f"{message_id}",
            "timestamp": timestamp,
            "reporter": f"reporter_{chr(rnd.randint(65, 66))}",
            "topic": f"topic_{chr(rnd.randint(65, 66))}",
            "tags": {"some_tag": "some_tag_value"},
            "version": 1,
            "details": '{"some_details":"some_details_value"}',
        }
        yield event


@pytest.fixture
def jasoos_event_list_generator_factory(random_seed) -> Callable:
    def jasoos_event_list_generator(
        start_datetime: datetime, end_datetime: datetime, num_of_events: int
    ) -> List[JasoosEvent]:
        jasoos_event_list = []
        event_dicts = event_dict_generator(
            start_datetime=start_datetime, end_datetime=end_datetime, rnd=random_seed
        )
        for i in range(0, num_of_events):
            event_dict = next(event_dicts)
            jasoos_event = JasoosEvent(event_dict=event_dict)
            jasoos_event_list.append(jasoos_event)
        return jasoos_event_list

    return jasoos_event_list_generator


@pytest.fixture
def bucket_event_populator():
    def populate_bucket_with_events(
        s3_bucket: boto3.resources.base.ServiceResource, jasoos_events: List[JasoosEvent]
    ) -> None:
        for event in jasoos_events:
            s3_bucket.put_object(Bucket=s3_bucket.name, Body=event.event_bytes, Key=event.s3_key)
            key = (
                moto.s3.models.s3_backends["123456789012"]["global"]
                .buckets[s3_bucket.name]
                .keys[event.s3_key]
            )
            key.last_modified = event.s3_last_modified

    return populate_bucket_with_events
