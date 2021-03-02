import logging
import os
from dengbase.aws.s3_hook import S3Hook
from dengbase.logger import logger
from typing import List
from urllib.parse import ParseResult, urlparse

logger.setLevel(logging.INFO)


def get_target_s3_uri() -> ParseResult:
    raw_uri = os.environ["S3_TARGET_URI"]
    return urlparse(raw_uri)


def get_source_s3_uri() -> ParseResult:
    raw_uri = os.environ["S3_SOURCE_URI"]
    return urlparse(raw_uri)


def get_new_s3_files_to_transfer(
    s3_hook: S3Hook, source_s3_uri: ParseResult, target_s3_uri: ParseResult
) -> List[str]:

    # this makes the assumption that files just sit in the source without
    # higher level directory but files sit in the target under a directory
    source_keys = s3_hook.list_keys(bucket_name=source_s3_uri.netloc, prefix=source_s3_uri.path)
    target_keys = s3_hook.list_keys(bucket_name=target_s3_uri.netloc, prefix="summa/")
    target_keys = [os.path.basename(target_key) for target_key in target_keys]

    source_keys_set = set(source_keys)
    target_keys_set = set(target_keys)

    new_files = source_keys_set - target_keys_set
    new_files_list = list(new_files)

    return new_files_list


def transfer_files(
    s3_hook: S3Hook, source_s3_uri: ParseResult, target_s3_uri: ParseResult, new_files: List[str]
) -> None:
    # this makes the assumption that files just sit in the source without
    # higher level directory but files sit in the target under a director
    for new_file in new_files:
        source_key = new_file
        target_key = f"{target_s3_uri.path.lstrip('/')}/{new_file}"

        logger.info(f"Transfering {source_key} to {target_key}")

        s3_hook.copy_object(
            source_bucket_key=source_key,
            dest_bucket_key=target_key,
            source_bucket_name=source_s3_uri.netloc,
            dest_bucket_name=target_s3_uri.netloc,
        )


def main():
    s3_hook = S3Hook()
    source_uri = get_source_s3_uri()
    target_uri = get_target_s3_uri()

    new_files = get_new_s3_files_to_transfer(
        s3_hook=s3_hook, source_s3_uri=source_uri, target_s3_uri=target_uri
    )

    transfer_files(
        s3_hook=s3_hook, source_s3_uri=source_uri, target_s3_uri=target_uri, new_files=new_files
    )


if __name__ == "__main__":
    main()
