import asyncio
from aiobotocore.session import ClientCreatorContext, get_session
from dengbase.logger import logger

MAX_CONCURRENT_DOWNLOADS = 500
MAX_DOWNLOADER_TASKS = 2000


async def async_download_keys_to_queue(
    s3_bucket: str, download_queue: asyncio.Queue, snowflake_queue: asyncio.Queue
) -> None:
    session = get_session()
    semaphore = asyncio.Semaphore(MAX_CONCURRENT_DOWNLOADS)

    async with session.create_client("s3") as s3_client:
        tasks = []
        while True:
            try:
                s3_key = download_queue.get_nowait()
            except asyncio.QueueEmpty:
                await asyncio.sleep(2)
                continue
            if s3_key is None:
                logger.info("All keys processed, stopping downloader.")
                break

            task = asyncio.create_task(
                _async_key_downloader(
                    s3_client=s3_client,
                    s3_bucket=s3_bucket,
                    s3_key=s3_key["key"],
                    snowflake_queue=snowflake_queue,
                    semaphore=semaphore,
                )
            )
            tasks.append(task)

            if len(tasks) >= MAX_DOWNLOADER_TASKS:
                await asyncio.gather(*tasks)
                logger.info(f"Downloaded {len(tasks)} keys")
                tasks = []

        if tasks:
            await asyncio.gather(*tasks)
            logger.info(f"Downloaded {len(tasks)} keys")
            await snowflake_queue.put(None)


async def _async_key_downloader(
    s3_client: ClientCreatorContext,
    s3_bucket: str,
    s3_key: str,
    snowflake_queue: asyncio.Queue,
    semaphore: asyncio.Semaphore,
) -> None:
    async with semaphore:
        response = await s3_client.get_object(Bucket=s3_bucket, Key=s3_key)
        s3_object = await response["Body"].read()
        while s3_object:
            try:
                snowflake_queue.put_nowait(
                    {
                        "s3_key": s3_key,
                        "bytes": s3_object,
                        "last_modified": response["LastModified"],
                    }
                )
                s3_object = None
            except asyncio.QueueFull:
                await asyncio.sleep(2)
