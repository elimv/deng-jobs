from textwrap import dedent
from typing import Dict, List

from python.onyx.batch import Batch
from python.onyx.file_meta import FileMeta
from python.onyx.utils import get_slack_channel_name, get_slack_secret_name
from python.utils.hook_adapter import get_slack_hook_from_secret

SLACK_BLOCK_CHAR_LIMIT = 2700


def alert(file_meta: FileMeta):
    batch = retrieve_batch_contents(file_meta=file_meta)
    blocks = generate_message_blocks_from_batch(batch=batch)
    post_slack_message(blocks=blocks)


def retrieve_batch_contents(file_meta: FileMeta) -> Batch:
    batch = Batch(file_meta=file_meta)
    batch.retrieve_records_from_snowflake()
    return batch


def generate_message_blocks_from_batch(batch: Batch) -> List[Dict]:
    if batch.records:
        header_block = generate_header_block(batch=batch)
        record_blocks = generate_record_blocks_from_batch(batch=batch)
        blocks = [header_block] + record_blocks

    else:
        blocks = [generate_no_record_block(batch=batch)]
    return blocks


def generate_header_block(batch: Batch) -> Dict:
    dt = f"{batch.file_meta.dt.date()}"
    header = (
        f"{len(list(batch.iter_records()))} Records Found"
        f" for FileType={batch.file_meta.file_type.__class__.__name__} on {dt}\n"
    )
    header_block = {"type": "section", "text": {"type": "mrkdwn", "text": header}}
    return header_block


def generate_record_blocks_from_batch(batch: Batch) -> List[Dict]:
    record_blocks = []
    block_text = "\n"
    for record in batch.iter_records():
        record_string = record.to_string() + "\n"
        if len(block_text) + len(record_string) > SLACK_BLOCK_CHAR_LIMIT:
            record_blocks.append(generate_text_block(text=block_text))
            block_text = "\n"
        block_text += record_string
    record_blocks.append(generate_text_block(text=block_text))
    return record_blocks


def generate_no_record_block(batch: Batch) -> Dict:
    dt = f"{batch.file_meta.dt.date()}"
    no_record = (
        f"No Records Found for FileType={batch.file_meta.file_type.__class__name__} on {dt}\n"
    )
    no_record_block = {"type": "section", "text": {"type": "mrkdwn", "text": no_record}}
    return no_record_block


def generate_text_block(text: str) -> Dict:
    text = dedent(text)
    block_text = f"""
    ```
    {text}
    ```
    """
    block_text = dedent(block_text.strip())
    block = {"type": "section", "text": {"type": "mrkdwn", "text": block_text}}
    return block


def post_slack_message(blocks: List[Dict]):
    slack_secret_name = get_slack_secret_name()
    slack_channel = get_slack_channel_name()
    slack_hook = get_slack_hook_from_secret(secret_name=slack_secret_name)

    slack_hook.client.chat_postMessage(channel=slack_channel, icon_emoji=":pray:", blocks=blocks)
