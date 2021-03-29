from dengbase.aws.s3_hook import S3Hook

from python.eventing.s3_sync import (
    get_new_s3_files_to_transfer,
    get_source_s3_uri,
    get_target_s3_uri,
    transfer_files,
)


def test_get_new_s3_files_to_transfer_only_returns_files_not_already_in_target(
    source_bucket, target_bucket, s3_client, tmp_path
):
    file_text = "test"
    source_file = tmp_path / "source.txt"
    source_file.write_text(file_text)

    s3_client.upload_file(source_file.as_posix(), "source-bucket", "A")
    s3_client.upload_file(source_file.as_posix(), "source-bucket", "B")
    s3_client.upload_file(source_file.as_posix(), "source-bucket", "C")
    s3_client.upload_file(source_file.as_posix(), "source-bucket", "D")
    s3_client.upload_file(source_file.as_posix(), "source-bucket", "E")

    s3_client.upload_file(source_file.as_posix(), "target-bucket", "summa/A")
    s3_client.upload_file(source_file.as_posix(), "target-bucket", "summa/B")

    s3_hook = S3Hook()
    target_uri = get_target_s3_uri()
    source_uri = get_source_s3_uri()
    diff = get_new_s3_files_to_transfer(
        s3_hook=s3_hook, source_parse_result=source_uri, target_parse_result=target_uri
    )

    assert sorted(diff) == ["C", "D", "E"]


def test_transfer_files(source_bucket, target_bucket, s3_client, tmp_path):
    file_text = "test"
    source_file = tmp_path / "source.txt"
    source_file.write_text(file_text)

    s3_client.upload_file(source_file.as_posix(), "source-bucket", "A")
    s3_client.upload_file(source_file.as_posix(), "source-bucket", "B")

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
        s3_hook=s3_hook,
        source_parse_result=source_uri,
        target_parse_result=target_uri,
        new_files=new_files,
    )

    post_sync_target_contents = s3_client.list_objects_v2(Bucket="target-bucket")
    post_sync_target_keys = [content["Key"] for content in post_sync_target_contents["Contents"]]
    assert sorted(post_sync_target_keys) == ["summa/A", "summa/B"]
