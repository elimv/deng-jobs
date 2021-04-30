from textwrap import dedent

from python.onyx.batch import Batch
from python.onyx.file_meta import FileMeta
from python.onyx.utils import get_slack_channel_name, get_slack_secret_name
from python.utils.hook_adapter import get_slack_hook_from_secret


def retrieve_batch_contents(file_meta: FileMeta) -> Batch:
    batch = Batch(file_meta=file_meta)
    batch.retrieve_records_from_snowflake()
    return batch


def construct_slack_message_from_batch(batch: Batch) -> str:

    dt = f"{batch.file_meta.dt.date()}"

    if batch.records:
        header = (
            f"{len(list(batch.iter_records()))} Records Found"
            f" for FileType={batch.file_meta.file_type.__class__.__name__} on {dt}"
        )

        record_msg = "\n"

        for _record in batch.iter_records():
            record_msg += _record.to_string()
            record_msg += "\n"

        record_msg = dedent(record_msg)

        msg = f"""
        {header}

        ```
        {record_msg}
        ```
        """

        msg = dedent(msg.strip())

    else:
        msg = f"No Records Found for FileType={batch.file_meta.file_type.__class__} on {dt}"

    return msg


def post_slack_message(msg: str):
    slack_secret_name = get_slack_secret_name()
    slack_channel = get_slack_channel_name()
    slack_hook = get_slack_hook_from_secret(secret_name=slack_secret_name)
    blocks = [{"type": "section", "text": {"type": "mrkdwn", "text": msg}}]

    slack_hook.client.chat_postMessage(channel=slack_channel, icon_emoji=":pray:", blocks=blocks)


def alert(file_meta: FileMeta):
    batch = retrieve_batch_contents(file_meta=file_meta)
    msg = construct_slack_message_from_batch(batch=batch)
    post_slack_message(msg=msg)
