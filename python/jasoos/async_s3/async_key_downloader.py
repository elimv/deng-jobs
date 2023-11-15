import asyncio
from aiobotocore.session import ClientCreatorContext, get_session
from dengbase.logger import logger

MAX_CONCURRENT_DOWNLOADS = 250
MAX_DOWNLOADER_TASKS = 500


async def async_download_keys_to_queue(
    s3_bucket: str, download_queue: asyncio.Queue, snowflake_queue: asyncio.Queue
) -> None:
    session = get_session()
    semaphore = asyncio.Semaphore(MAX_CONCURRENT_DOWNLOADS)

    async with session.create_client("s3") as s3_client:
        tasks = []
        for i in range(MAX_DOWNLOADER_TASKS):
            task = asyncio.create_task(
                _async_key_downloader(
                    s3_client=s3_client,
                    s3_bucket=s3_bucket,
                    snowflake_queue=snowflake_queue,
                    download_queue=download_queue,
                    semaphore=semaphore,
                )
            )
            tasks.append(task)

        results = await asyncio.gather(*tasks)
        logger.info(f"Downloaded {sum(results)} keys")
        await snowflake_queue.put(None)


async def _async_key_downloader(
    s3_client: ClientCreatorContext,
    s3_bucket: str,
    snowflake_queue: asyncio.Queue,
    download_queue: asyncio.Queue,
    semaphore: asyncio.Semaphore,
) -> None:
    download_count = 0
    async with semaphore:
        while s3_key := await download_queue.get():
            if not s3_key:
                break
            response = await s3_client.get_object(Bucket=s3_bucket, Key=s3_key["key"])
            s3_object = await response["Body"].read()
            await snowflake_queue.put(
                {
                    "s3_key": s3_key["key"],
                    "bytes": s3_object,
                    "last_modified": response["LastModified"],
                }
            )
            download_count += 1
        await download_queue.put(None)
        return download_count
