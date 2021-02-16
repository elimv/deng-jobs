from dengbase.aws.s3_hook import S3Hook
from tempfile import NamedTemporaryFile

from python.summa.s3_sync import (
    get_s3_contents_diff,
    get_source_s3_uri,
    get_target_s3_uri,
    transfer_files,
)


def test_get_contents_diff(source_bucket, target_bucket, s3_client):
    file_text = "test"
    with NamedTemporaryFile(delete=True, suffix=".txt") as tmp:
        with open(tmp.name, "w", encoding="UTF-8") as f:
            f.write(file_text)

        s3_client.upload_file(tmp.name, "source-bucket", "A")
        s3_client.upload_file(tmp.name, "source-bucket", "B")
        s3_client.upload_file(tmp.name, "source-bucket", "C")
        s3_client.upload_file(tmp.name, "source-bucket", "D")
        s3_client.upload_file(tmp.name, "source-bucket", "E")

        s3_client.upload_file(tmp.name, "target-bucket", "summa/A")
        s3_client.upload_file(tmp.name, "target-bucket", "summa/B")

    s3_hook = S3Hook()
    target_uri = get_target_s3_uri()
    source_uri = get_source_s3_uri()
    diff = get_s3_contents_diff(s3_hook=s3_hook, source_s3_uri=source_uri, target_s3_uri=target_uri)

    assert sorted(diff) == ["C", "D", "E"]


def test_transfer_files(source_bucket, target_bucket, s3_client):
    file_text = "test"
    with NamedTemporaryFile(delete=True, suffix=".txt") as tmp:
        with open(tmp.name, "w", encoding="UTF-8") as f:
            f.write(file_text)

        s3_client.upload_file(tmp.name, "source-bucket", "A")
        s3_client.upload_file(tmp.name, "source-bucket", "B")

    pre_sync_source_contents = s3_client.list_objects_v2(Bucket="source-bucket")
    pre_sync_source_keys = [content["Key"] for content in pre_sync_source_contents["Contents"]]
    assert sorted(pre_sync_source_keys) == ["A", "B"]

    pre_sync_target_contents = s3_client.list_objects_v2(Bucket="target-bucket")
    assert pre_sync_target_contents["KeyCount"] == 0

    s3_hook = S3Hook()
    target_uri = get_target_s3_uri()
    source_uri = get_source_s3_uri()
    new_files = ["A", "B"]

    transfer_files(
        s3_hook=s3_hook, source_s3_uri=source_uri, target_s3_uri=target_uri, new_files=new_files
    )

    post_sync_target_contents = s3_client.list_objects_v2(Bucket="target-bucket")
    post_sync_target_keys = [content["Key"] for content in post_sync_target_contents["Contents"]]
    assert sorted(post_sync_target_keys) == ["summa/A", "summa/B"]
