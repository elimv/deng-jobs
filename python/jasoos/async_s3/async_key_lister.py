import asyncio
from aiobotocore.config import AioConfig
from aiobotocore.session import ClientCreatorContext, get_session
from asyncio import BoundedSemaphore, Queue
from dengbase.logger import logger
from typing import Dict, List

from python.jasoos.utils.s3_filter import JasoosS3Filter

MAX_POOL_CONNECTIONS = 500


async def async_list_keys_in_prefixes_to_queue(
    s3_bucket: str,
    s3_key_prefixes: List[str],
    download_queue: Queue,
    s3_filter: JasoosS3Filter,
) -> Dict[str, List]:
    logger.info("Starting async S3 key lister")
    await _async_list_keys_in_prefixes(
        s3_bucket=s3_bucket,
        s3_key_prefixes=s3_key_prefixes,
        download_queue=download_queue,
        s3_filter=s3_filter,
    )
    logger.info("All new S3 keys listed and pushed to download queue")
    await download_queue.put(None)


async def _async_list_keys_in_prefixes(
    s3_bucket: str, s3_key_prefixes: List[str], download_queue: Queue, s3_filter: JasoosS3Filter
) -> Dict[str, List]:
    config = AioConfig(max_pool_connections=MAX_POOL_CONNECTIONS)
    session = get_session()
    semaphore = BoundedSemaphore(MAX_POOL_CONNECTIONS)

    async with session.create_client("s3", config=config) as s3_client:
        tasks = [
            _async_list_keys_in_prefix(
                s3_client=s3_client,
                s3_bucket=s3_bucket,
                s3_key_prefix=s3_key_prefix,
                semaphore=semaphore,
                download_queue=download_queue,
                s3_filter=s3_filter,
            )
            for s3_key_prefix in s3_key_prefixes
        ]

        counts = await asyncio.gather(*tasks)
    logger.info(f"Found a total of {sum(counts)} new potential keys")


async def _async_list_keys_in_prefix(
    s3_client: ClientCreatorContext,
    s3_bucket: str,
    s3_key_prefix: str,
    semaphore: BoundedSemaphore,
    download_queue: Queue,
    s3_filter: JasoosS3Filter,
) -> Dict[str, list]:
    async with semaphore:
        paginator = s3_client.get_paginator("list_objects_v2")
        key_count = 0
        new_key_count = 0
        async for page in paginator.paginate(
            Bucket=s3_bucket, Prefix=s3_key_prefix.rstrip("/") + "/", Delimiter="/"
        ):
            for item in page["Contents"]:
                key_count += 1
                if s3_filter.is_s3_key_new(item["Key"], item["LastModified"]):
                    new_key_count += 1
                    while item:
                        try:
                            download_queue.put_nowait(
                                {
                                    "key": item["Key"],
                                    "last_modified": item["LastModified"],
                                }
                            )
                            item = None
                        except asyncio.QueueFull:
                            await asyncio.sleep(2)

    logger.info(
        f"{new_key_count}/{key_count} potentially new keys found in prefix '{s3_key_prefix}'"
    )
    return new_key_count
