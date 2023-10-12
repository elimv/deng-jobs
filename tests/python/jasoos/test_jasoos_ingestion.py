from datetime import datetime, date
import uuid
import random
from dataclasses import dataclass, field
import json

rnd = random.Random()
rnd.seed("aBetterWayToStay")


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

    def __post_init__(self):
        self.timestamp = self.event_dict["timestamp"]
        self.message_id = self.event_dict["messageId"]
        self.reporter = self.event_dict["reporter"]
        self.topic = self.event_dict["topic"]
        self.event_str = json.dumps(self.event_dict)
        self.event_bytes = bytes(self.event_str, "utf8")
        self.s3_last_modified = datetime.fromtimestamp(self.timestamp + rnd.randint(1, 5))
        self.date_prefix = str(self.s3_last_modified.date())
        self.s3_key = f"{self.reporter}/{self.topic}/{self.date_prefix}/{self.message_id}"


def event_dict_generator(start_datetime: datetime, end_datetime: datetime):
    def message_id_generator():
        while True:
            yield uuid.UUID(int=rnd.getrandbits(128), version=4)

    for message_id in message_id_generator():
        event = {
            "messageId": f"{message_id}",
            "timestamp": rnd.randint(start_datetime.timestamp(), end_datetime.timestamp()),
            "reporter": f"reporter_{chr(rnd.randint(65, 90))}",
            "topic": f"topic_{chr(rnd.randint(65, 90))}",
            "tags": {"some_tag": "some_tag_value"},
            "version": 1,
            "details": '{"some_details":"some_details_value"}',
        }
        yield event


def test_jasoos():
    events_dict = event_dict_generator(datetime(2023, 5, 1), datetime(2023, 6, 1))
    for _ in range(10):
        print(next(events_dict))
