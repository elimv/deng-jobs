import pytest
from click.testing import CliRunner
from datetime import date

from python.bluesky.sync_s3_buckets import (
    generate_source_prefix,
    generate_target_uri,
    sync_files,
    sync_local_to_sonder_s3,
    sync_marriott_s3_to_local,
)


@pytest.fixture(autouse=True)
def marriott_fdf_aws_credentials(monkeypatch):
    monkeypatch.setenv("MARRIOTT_FDF_AWS_ACCESS_KEY_ID", "test")
    monkeypatch.setenv("MARRIOTT_FDF_AWS_SECRET_ACCESS_KEY", "test")
    monkeypatch.setenv("MARRIOTT_FDF_AWS_DEFAULT_REGION", "us-east-1")


def test_files_get_downloaded_from_marriott_bucket(
    marriott_report_factory, mock_s3, tmp_path, moto_server
):
    bucket_name = "marriott_bucket"
    mock_s3.create_bucket(Bucket=bucket_name)

    report_date = date(2024, 12, 5)
    owner_id = "12345"
    feed_name = "revenue"
    report = marriott_report_factory(
        source_bucket_name=bucket_name,
        report_date=report_date,
        feed_name=feed_name,
        owner_id=owner_id,
    )

    source_prefix = generate_source_prefix(owner_id, feed_name, report_date)
    source_uri = f"s3://{report['source_bucket_name']}/{source_prefix}"

    mock_s3.put_object(
        Bucket=bucket_name,
        Body=report["report_csv_body"],
        Key=f"{report['source_key']}",
    )

    sync_marriott_s3_to_local(
        source_uri=source_uri,
        temp_dir=str(tmp_path),
    )
    assert (tmp_path / f"{feed_name}_{report_date.strftime('%Y%m%d')}.csv").read_bytes() == report[
        "report_csv_body"
    ]


def test_download_from_marriott_fails_if_missing_env_vars(monkeypatch):
    monkeypatch.delenv("MARRIOTT_FDF_AWS_ACCESS_KEY_ID")
    with pytest.raises(ValueError):
        sync_marriott_s3_to_local(
            source_uri="test",
            temp_dir="tmp",
        )


def test_files_get_uploaded_to_sonder_bucket(
    marriott_report_factory, mock_s3, tmp_path, moto_server
):
    bucket_name = "sonder_bucket"
    mock_s3.create_bucket(Bucket=bucket_name)

    report_date = date(2024, 12, 5)
    owner_id = "12345"
    feed_name = "revenue"
    report = marriott_report_factory(
        source_bucket_name=bucket_name,
        report_date=report_date,
        feed_name=feed_name,
        owner_id=owner_id,
    )

    file_path = tmp_path / f"{feed_name}_{report_date.strftime('%Y%m%d')}.csv"
    file_path.write_bytes(report["report_csv_body"])

    target_uri = generate_target_uri(bucket_name, feed_name, report_date)

    sync_local_to_sonder_s3(
        temp_dir=tmp_path,
        target_uri=target_uri,
    )

    assert (
        mock_s3.get_object(
            Bucket=bucket_name,
            Key=report["target_key"],
        )["Body"].read()
        == report["report_csv_body"]
    )


def test_sync_s3_buckets_end_to_end(marriott_report_factory, mock_s3, tmp_path):
    source_bucket = "marriott_bucket_2"
    target_bucket = "sonder_bucket_2"
    mock_s3.create_bucket(Bucket=source_bucket)
    mock_s3.create_bucket(Bucket=target_bucket)

    new_reports = [
        marriott_report_factory(
            source_bucket_name=source_bucket,
            report_date=date(2024, 12, 5),
            feed_name="revenue",
            owner_id="12345",
        ),
        marriott_report_factory(
            source_bucket_name=source_bucket,
            report_date=date(2024, 12, 6),
            feed_name="revenue",
            owner_id="12345",
        ),
    ]

    existing_reports = [
        new_reports[0],
        marriott_report_factory(
            source_bucket_name=target_bucket,
            report_date=date(2024, 12, 4),
            feed_name="revenue",
            owner_id="12345",
        ),
    ]

    for report in new_reports:
        mock_s3.put_object(
            Bucket=source_bucket,
            Body=report["report_csv_body"],
            Key=report["source_key"],
        )
    for report in existing_reports:
        mock_s3.put_object(
            Bucket=target_bucket,
            Body=report["report_csv_body"],
            Key=report["target_key"],
        )

    runner = CliRunner()
    result = runner.invoke(
        sync_files,
        [
            "--feed-name",
            "revenue",
            "--report-date",
            "2024-12-06",
            "--owner-id",
            "12345",
            "--source-bucket",
            source_bucket,
            "--target-bucket",
            target_bucket,
        ],
    )

    assert result.exit_code == 0
    target_s3_objects = mock_s3.list_objects_v2(Bucket=target_bucket)
    assert len(target_s3_objects["Contents"]) == 3
