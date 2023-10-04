import asyncio
import random
from aiobotocore.config import AioConfig
from aiobotocore.session import ClientCreatorContext, get_session
from asyncio import BoundedSemaphore
from dengbase.logger import logger
from typing import Dict, List

MAX_POOL_CONNECTIONS = 100


async def async_s3_prefix_lister(
    s3_client: ClientCreatorContext,
    s3_bucket: str,
    s3_key_prefix: str,
    semaphore: BoundedSemaphore,
) -> Dict[str, list]:
    async with semaphore:
        paginator = s3_client.get_paginator("list_objects_v2")
        s3_keys = {s3_key_prefix: []}
        async for page in paginator.paginate(
            Bucket=s3_bucket, Prefix=s3_key_prefix.rstrip("/") + "/", Delimiter="/"
        ):
            if "Contents" in page:
                s3_keys[s3_key_prefix].extend(
                    [
                        {
                            "key": item["Key"],
                            "last_modified": item["LastModified"],
                        }
                        for item in page["Contents"]
                    ]
                )

            if "CommonPrefixes" in page:
                s3_keys[s3_key_prefix].extend(
                    [
                        item["Prefix"].split(f"{s3_key_prefix}/")[1].rstrip("/")
                        for item in page["CommonPrefixes"]
                    ]
                )

    return s3_keys


async def async_s3_prefixes_lister(s3_bucket: str, s3_key_prefixes: List[str]) -> Dict[str, List]:
    config = AioConfig(max_pool_connections=MAX_POOL_CONNECTIONS)
    session = get_session()
    semaphore = BoundedSemaphore(MAX_POOL_CONNECTIONS)
    async with session.create_client("s3", config=config) as s3_client:
        tasks = [
            async_s3_prefix_lister(
                s3_client=s3_client,
                s3_bucket=s3_bucket,
                s3_key_prefix=s3_key_prefix,
                semaphore=semaphore,
            )
            for s3_key_prefix in s3_key_prefixes
        ]
        s3_keys_dict = {
            prefix: children
            for prefixes in await asyncio.gather(*tasks)
            for prefix, children in prefixes.items()
        }
    return s3_keys_dict


def async_list_s3_prefixes(
    s3_bucket: str, s3_key_prefixes: List[str], testing: bool = False
) -> Dict[str, List]:
    if testing:
        logger.info("Running in testing mode, using a sample subset of prefixes...")
        s3_key_prefixes = random.sample(s3_key_prefixes, min(10, len(s3_key_prefixes)))
    loop = asyncio.get_event_loop()
    s3_keys = loop.run_until_complete(
        async_s3_prefixes_lister(s3_key_prefixes=s3_key_prefixes, s3_bucket=s3_bucket)
    )
    logger.info(
        f"{len([value for values in s3_keys.values() for value in values])} S3 objects found"
    )
    return s3_keys
