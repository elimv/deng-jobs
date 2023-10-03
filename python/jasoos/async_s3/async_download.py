import asyncio
from asyncio import BoundedSemaphore
from typing import List

from aiobotocore.config import AioConfig
from aiobotocore.session import ClientCreatorContext, get_session

from dengbase.logger import logger
from typing import Dict

MAX_POOL_CONNECTIONS = 100


async def async_s3_key_downloader(
    s3_client: ClientCreatorContext,
    s3_bucket: str,
    s3_key: str,
    semaphore: BoundedSemaphore,
) -> Dict:
    async with semaphore:
        response = await s3_client.get_object(Bucket=s3_bucket, Key=s3_key)
        s3_object = await response["Body"].read()

    return {"s3_key": s3_key, "bytes": s3_object, "last_modified": response["LastModified"]}


async def async_s3_keys_downloader(s3_bucket: str, s3_keys: List[str]) -> Dict:
    config = AioConfig(max_pool_connections=MAX_POOL_CONNECTIONS)
    session = get_session()
    semaphore = BoundedSemaphore(MAX_POOL_CONNECTIONS)
    async with session.create_client("s3", config=config) as s3_client:
        tasks = [
            async_s3_key_downloader(
                s3_client=s3_client,
                s3_bucket=s3_bucket,
                s3_key=s3_key,
                semaphore=semaphore,
            )
            for s3_key in s3_keys
        ]
        downloaded_s3_objects = await asyncio.gather(*tasks)
    return downloaded_s3_objects


def async_download_s3_keys(s3_bucket: str, s3_keys: List[str]) -> List[Dict]:
    loop = asyncio.get_event_loop()
    downloaded_s3_objects = loop.run_until_complete(
        async_s3_keys_downloader(s3_keys=s3_keys, s3_bucket=s3_bucket)
    )
    logger.info(f"{len(downloaded_s3_objects)} S3 objects retrieved asynchronously")
    return downloaded_s3_objects
