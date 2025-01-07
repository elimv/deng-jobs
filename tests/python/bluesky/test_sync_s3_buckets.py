from click.testing import CliRunner

from python.bluesky.sync_s3_buckets import (
    generate_source_prefix,
    generate_target_prefix,
    generate_target_uri,
    sync_files,
    sync_local_to_sonder_s3,
    sync_marriott_s3_to_local,
)


def test_files_get_downloaded_from_marriott_bucket(
    marriott_report_factory, mock_s3, tmp_path, moto_server
):
    bucket_name = "marriott_bucket"
    mock_s3.create_bucket(Bucket=bucket_name)

    date = "20241205"
    owner_id = "12345"
    feed_name = "revenue"
    report = marriott_report_factory(
        bucket_name=bucket_name,
        date=date,
        feed_name=feed_name,
        owner_id=owner_id,
    )

    source_prefix = generate_source_prefix(owner_id, feed_name, date)
    source_uri = f"s3://{report['bucket_name']}/{source_prefix}"

    mock_s3.put_object(
        Bucket=bucket_name,
        Body=report["report_csv_body"],
        Key=f"{source_prefix}/{date}_{feed_name}.csv",
    )

    sync_marriott_s3_to_local(
        source_uri=source_uri,
        temp_dir=str(tmp_path),
        marriott_aws_access_key_id="test",
        marriott_aws_secret_access_key="test",
        marriott_aws_default_region="us-west-2",
    )
    assert (tmp_path / f"{date}_{feed_name}.csv").read_bytes() == report["report_csv_body"]


def test_files_get_uploaded_to_sonder_bucket(
    marriott_report_factory, mock_s3, tmp_path, moto_server
):
    bucket_name = "sonder_bucket"
    mock_s3.create_bucket(Bucket=bucket_name)

    date = "20241205"
    owner_id = "12345"
    feed_name = "revenue"
    report = marriott_report_factory(
        bucket_name=bucket_name,
        date=date,
        feed_name=feed_name,
        owner_id=owner_id,
    )

    file_path = tmp_path / f"{date}_{feed_name}.csv"
    file_path.write_bytes(report["report_csv_body"])

    target_uri = generate_target_uri(bucket_name, feed_name, date)

    sync_local_to_sonder_s3(
        temp_dir=tmp_path,
        target_uri=target_uri,
    )

    target_prefix = generate_target_prefix(feed_name, date)
    assert (
        mock_s3.get_object(Bucket=bucket_name, Key=f"{target_prefix}/{date}_{feed_name}.csv")[
            "Body"
        ].read()
        == report["report_csv_body"]
    )


def test_sync_s3_buckets_end_to_end(marriott_report_factory, mock_s3, tmp_path):
    source_bucket = "marriott_bucket"
    target_bucket = "sonder_bucket"
    mock_s3.create_bucket(Bucket=source_bucket)
    mock_s3.create_bucket(Bucket=target_bucket)

    new_reports = [
        marriott_report_factory(
            bucket_name=source_bucket,
            date="20241205",
            feed_name="revenue",
            owner_id="12345",
        ),
        marriott_report_factory(
            bucket_name=source_bucket,
            date="20241206",
            feed_name="revenue",
            owner_id="12345",
        ),
    ]

    existing_reports = [
        new_reports[0],
        marriott_report_factory(
            bucket_name=target_bucket,
            date="20241204",
            feed_name="revenue",
            owner_id="12345",
        ),
    ]

    for report in new_reports:
        source_prefix = generate_source_prefix(
            report["owner_id"], report["feed_name"], report["date"]
        )
        mock_s3.put_object(
            Bucket=source_bucket,
            Body=report["report_csv_body"],
            Key=f"{source_prefix}/{report['date']}_{report['feed_name']}.csv",
        )
    for report in existing_reports:
        target_prefix = generate_target_prefix(report["feed_name"], report["date"])
        mock_s3.put_object(
            Bucket=target_bucket,
            Body=report["report_csv_body"],
            Key=f"{target_prefix}/{report['date']}_{report['feed_name']}.csv",
        )

    runner = CliRunner()
    result = runner.invoke(
        sync_files,
        [
            "--feed-name",
            "revenue",
            "--date",
            "2024-12-06",
            "--owner-id",
            "12345",
            "--source-bucket",
            source_bucket,
            "--target-bucket",
            target_bucket,
            "--marriott-aws-access-key-id",
            "test",
            "--marriott-aws-secret-access-key",
            "test",
            "--marriott-aws-default-region",
            "us-east-1",
        ],
    )

    assert result.exit_code == 0
    target_s3_objects = mock_s3.list_objects_v2(Bucket=target_bucket)
    assert len(target_s3_objects["Contents"]) == 3
