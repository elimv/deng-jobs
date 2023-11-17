import asyncio
from aiobotocore.session import ClientCreatorContext, get_session
from dengbase.logger import logger

CONCURRENT_DOWNLOADERS = 250


async def async_download_keys_to_queue(
    s3_bucket: str, download_queue: asyncio.Queue, snowflake_queue: asyncio.Queue
) -> None:
    session = get_session()

    async with session.create_client("s3") as s3_client:
        tasks = []
        for _ in range(CONCURRENT_DOWNLOADERS):
            task = asyncio.create_task(
                _async_key_downloader(
                    s3_client=s3_client,
                    s3_bucket=s3_bucket,
                    snowflake_queue=snowflake_queue,
                    download_queue=download_queue,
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
) -> None:
    download_count = 0
    while (s3_key := await download_queue.get()) is not None:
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
    # Put the None back in the queue so the other downloaders can stop
    await download_queue.put(None)
    return download_count
