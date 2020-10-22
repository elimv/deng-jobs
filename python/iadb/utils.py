from typing import NamedTuple


class S3Location(NamedTuple):
    bucket: str
    key: str
