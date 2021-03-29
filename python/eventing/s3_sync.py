from dataclasses import dataclass

import logging
import os
from dengbase.aws.s3_hook import S3Hook
from dengbase.logger import logger
from typing import List
from urllib.parse import urlparse

logger.setLevel(logging.INFO)


@dataclass
class S3ParseResult:
    s3_bucket: str
    s3_key: str

    @classmethod
    def from_uri(cls, uri: str) -> "S3ParseResult":
        url_parse_result = urlparse(url=uri)

        if not url_parse_result.netloc:
            raise ValueError("s3 uris must have a bucket")

        s3_bucket = url_parse_result.netloc
        s3_key = url_parse_result.path.lstrip("/")

        return cls(s3_bucket=s3_bucket, s3_key=s3_key)


def get_target_s3_uri() -> S3ParseResult:
    raw_uri = os.environ["S3_TARGET_URI"]
    return S3ParseResult.from_uri(raw_uri)


def get_source_s3_uri() -> S3ParseResult:
    raw_uri = os.environ["S3_SOURCE_URI"]
    return S3ParseResult.from_uri(raw_uri)


def get_relative_path(top_level_directory: str, full_path: str) -> str:
    if top_level_directory == "":
        relative_path = full_path
    elif full_path.startswith(top_level_directory):
        relative_path = full_path.replace(top_level_directory, "", 1).lstrip("/")
    else:
        raise ValueError("the full path is not relative to the top level directory")
    return relative_path


def get_new_s3_files_to_transfer(
    s3_hook: S3Hook, source_parse_result: S3ParseResult, target_parse_result: S3ParseResult
) -> List[str]:

    source_keys = s3_hook.list_keys(
        bucket_name=source_parse_result.s3_bucket, prefix=source_parse_result.s3_key
    )
    target_keys = s3_hook.list_keys(
        bucket_name=target_parse_result.s3_bucket, prefix=target_parse_result.s3_key
    )

    relative_source_keys = [
        get_relative_path(top_level_directory=source_parse_result.s3_key, full_path=key)
        for key in source_keys
    ]

    relative_target_keys = [
        get_relative_path(top_level_directory=target_parse_result.s3_key, full_path=key)
        for key in target_keys
    ]

    new_keys_set = set(relative_source_keys) - set(relative_target_keys)
    new_keys_list = list(new_keys_set)

    full_path_new_keys = [os.path.join(source_parse_result.s3_key, key) for key in new_keys_list]

    return full_path_new_keys


def transfer_files(
    s3_hook: S3Hook,
    source_parse_result: S3ParseResult,
    target_parse_result: S3ParseResult,
    new_files: List[str],
) -> None:
    for new_file in new_files:
        source_key = new_file
        relative_source_key = get_relative_path(
            top_level_directory=source_parse_result.s3_key, full_path=source_key
        )
        target_key = os.path.join(target_parse_result.s3_key, relative_source_key)

        logger.info(f"Transfering {source_key} to {target_key}")

        s3_hook.copy_object(
            source_bucket_key=source_key,
            dest_bucket_key=target_key,
            source_bucket_name=source_parse_result.s3_bucket,
            dest_bucket_name=target_parse_result.s3_bucket,
        )


def main():
    s3_hook = S3Hook()
    source_uri = get_source_s3_uri()
    target_uri = get_target_s3_uri()

    new_files = get_new_s3_files_to_transfer(
        s3_hook=s3_hook, source_parse_result=source_uri, target_parse_result=target_uri
    )

    transfer_files(
        s3_hook=s3_hook,
        source_parse_result=source_uri,
        target_parse_result=target_uri,
        new_files=new_files,
    )


if __name__ == "__main__":
    main()
