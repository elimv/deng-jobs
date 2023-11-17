import asyncio
import json
import os
import pandas as pd
from dengbase.logger import logger
from dengbase.sonder_snowflake import SonderSnowflake
from snowflake.connector.pandas_tools import write_pandas

BATCH_SIZE = 100000


async def async_load_to_snowflake_from_queue(
    snowflake_queue: asyncio.Queue, sonder_snowflake: SonderSnowflake
) -> int:
    batch = []
    num_of_files = 0
    while (item := await snowflake_queue.get()) is not None:
        if snowflake_queue.qsize() >= snowflake_queue.maxsize - 1:
            batch += _drain_queue(snowflake_queue)
            continue
        batch.append(item)
        if len(batch) >= BATCH_SIZE:
            logger.info(f"Flushing batch of {len(batch)} to Snowflake")
            num_of_files += _load_batch_to_snowflake(batch, sonder_snowflake)
            logger.info(f"{num_of_files} loaded to Snowflake so far")
            batch = []

    if batch:
        num_of_files += len(batch)
        logger.info(f"Flushing final batch of {len(batch)} to Snowflake")
        _load_batch_to_snowflake(batch, sonder_snowflake)

    logger.info("All items processed, stopping Snowflake loader.")
    logger.info(f"{num_of_files} total files loaded to Snowflake")
    return num_of_files


def _drain_queue(queue: asyncio.Queue) -> list:
    batch = []
    while not queue.empty():
        item = queue.get_nowait()
        if item is None:
            queue.put_nowait(None)
            break
        batch.append(item)
    return batch


def _load_batch_to_snowflake(batch: list, sonder_snowflake: SonderSnowflake) -> int:
    snowflake_table = os.getenv("SNOWFLAKE_TABLE").upper()
    snowflake_staging_table = f"{snowflake_table}_STAGING"
    dataframe_records = []
    for item in batch:
        json_event = json.loads(item["bytes"])
        try:
            dataframe_records.append(
                {
                    "FILE_NAME": item["s3_key"],
                    "MESSAGE_ID": json_event.get("messageId", os.path.basename(item["s3_key"])),
                    "TIMESTAMP": json_event["timestamp"],
                    "TOPIC": json_event["topic"],
                    "REPORTER": json_event["reporter"],
                    "TAGS": json.dumps(json_event["tags"]),
                    "VERSION": json_event["version"],
                    "PAYLOAD": json.dumps(json.loads(json_event["details"])),
                    "LAST_MODIFIED_S3_DATETIME_UTC": item["last_modified"],
                }
            )
        except Exception as e:
            logger.error(f"Failed to parse json event: {json_event}")
            raise e
    dataframe = pd.DataFrame.from_records(dataframe_records)
    write_pandas(df=dataframe, conn=sonder_snowflake.ctx, table_name=snowflake_staging_table)
    logger.info(f"Loaded {len(batch)} records to Snowflake.")
    return len(dataframe)
