import asyncio
from aiobotocore.session import ClientCreatorContext, get_session
from asyncio import BoundedSemaphore
from dengbase.logger import logger

MAX_CONCURRENT_DOWNLOADS = 500


async def async_download_keys_to_queue(
    s3_bucket: str, download_queue: asyncio.Queue, snowflake_queue: asyncio.Queue
) -> None:
    session = get_session()
    semaphore = BoundedSemaphore(MAX_CONCURRENT_DOWNLOADS)

    async with session.create_client("s3") as s3_client, asyncio.TaskGroup() as task_group:
        while s3_key := await download_queue.get():
            async with semaphore:
                task_group.create_task(
                    _async_key_downloader(
                        s3_client=s3_client,
                        s3_bucket=s3_bucket,
                        s3_key=s3_key["key"],
                        snowflake_queue=snowflake_queue,
                    )
                )
        logger.info("All keys downloaded, stopping key downloader.")
        await snowflake_queue.put(None)


async def _async_key_downloader(
    s3_client: ClientCreatorContext, s3_bucket: str, s3_key: str, snowflake_queue: asyncio.Queue
) -> None:
    response = await s3_client.get_object(Bucket=s3_bucket, Key=s3_key)
    s3_object = await response["Body"].read()
    await snowflake_queue.put(
        {"s3_key": s3_key, "bytes": s3_object, "last_modified": response["LastModified"]}
    )
