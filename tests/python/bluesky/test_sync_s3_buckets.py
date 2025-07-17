import pytest
from click.testing import CliRunner
from datetime import date
from pathlib import Path

from python.bluesky.sync_s3_buckets import (
    decrypt_files,
    generate_fdf_source_prefix,
    generate_target_uri,
    sync_files,
    sync_local_to_sonder_s3,
    sync_marriott_s3_to_local,
)


@pytest.mark.skip(
    reason="Skipping test until we have a way to test encryption without it randomely failing"
)
def test_files_are_decrypted_in_temp_directory(encrypted_file, gpg_key_pair, monkeypatch):
    encrypted_file_path, test_content = encrypted_file
    _, private_key = gpg_key_pair

    encrypted_files = list(encrypted_file_path.parent.glob("*"))

    monkeypatch.setattr("python.bluesky.sync_s3_buckets._get_private_key", lambda: private_key)

    decrypt_files(encrypted_file_path.parent)

    decrypted_file_path = Path(str(encrypted_file_path).replace(".gpg", ""))

    assert decrypted_file_path.exists()
    assert decrypted_file_path.read_text() == test_content

    decrypted_files = list(encrypted_file_path.parent.glob("*"))
    assert len(decrypted_files) == len(
        encrypted_files
    ), f"Expected 1 file in temp directory, found {len(decrypted_files)}"

    for decrypted_file in decrypted_files:
        assert (
            decrypted_file.suffix == ".txt"
        ), f"Expected .txt extension, found {decrypted_file.suffix}"


def test_files_get_downloaded_from_marriott_bucket(
    marriott_fdf_report_factory, mock_s3, tmp_path, moto_server
):
    bucket_name = "marriott_bucket"
    mock_s3.create_bucket(Bucket=bucket_name)

    report_date = date(2024, 12, 5)
    owner_id = "12345"
    feed_name = "revenue"
    report = marriott_fdf_report_factory(
        source_bucket_name=bucket_name,
        report_date=report_date,
        feed_name=feed_name,
        owner_id=owner_id,
    )

    source_prefix = generate_fdf_source_prefix(
        owner_id, feed_name, report_date, date_format="%Y%m%d"
    )
    source_uri = f"s3://{report.source_bucket}/{source_prefix}"

    mock_s3.put_object(Bucket=bucket_name, Body=report.report_data.to_csv(), Key=report.source_key)

    sync_marriott_s3_to_local(
        source_uri=source_uri,
        temp_dir=str(tmp_path),
    )
    assert (
        tmp_path / f"{feed_name}_{report_date.strftime('%Y%m%d')}.csv"
    ).read_bytes() == report.report_data.to_csv()


def test_files_get_downloaded_from_marriott_bucket_when_date_format_changes(
    marriott_fdf_report_factory, mock_s3, tmp_path, moto_server
):
    bucket_name = "marriott_bucket"
    mock_s3.create_bucket(Bucket=bucket_name)

    report_date = date(2024, 12, 5)
    owner_id = "12345"
    feed_name = "revenue"
    report = marriott_fdf_report_factory(
        source_bucket_name=bucket_name,
        report_date=report_date,
        feed_name=feed_name,
        owner_id=owner_id,
        date_format="%Y-%m-%d",
    )

    source_prefix = generate_fdf_source_prefix(
        owner_id, feed_name, report_date, date_format="%Y-%m-%d"
    )
    source_uri = f"s3://{report.source_bucket}/{source_prefix}"

    mock_s3.put_object(Bucket=bucket_name, Body=report.report_data.to_csv(), Key=report.source_key)

    sync_marriott_s3_to_local(
        source_uri=source_uri,
        temp_dir=str(tmp_path),
    )
    assert (
        tmp_path / f"{feed_name}_{report_date.strftime('%Y%m%d')}.csv"
    ).read_bytes() == report.report_data.to_csv()


def test_files_get_downloaded_when_date_suffix_is_standardized(
    marriott_fdf_report_factory, mock_s3, tmp_path, moto_server
):
    source_bucket = "marriott_bucket_3"
    target_bucket = "sonder_bucket_3"
    mock_s3.create_bucket(Bucket=source_bucket)
    mock_s3.create_bucket(Bucket=target_bucket)

    report_date = date(2024, 12, 5)
    owner_id = "12345"
    feed_name = "revenue"
    report = marriott_fdf_report_factory(
        source_bucket_name=source_bucket,
        report_date=report_date,
        feed_name=feed_name,
        owner_id=owner_id,
    )

    new_source_key = report.source_key.replace(
        f"{report_date.strftime('%Y%m%d')}.csv", f"{report_date.strftime('%Y-%m-%d')}.csv", 1
    )
    mock_s3.put_object(Bucket=source_bucket, Body=report.report_data.to_csv(), Key=new_source_key)

    runner = CliRunner()
    result = runner.invoke(
        sync_files,
        [
            "--feed-name",
            "revenue",
            "--report-date",
            "2024-12-05",
            "--owner-id",
            "12345",
            "--source-bucket",
            source_bucket,
            "--target-bucket",
            target_bucket,
        ],
    )

    assert result.exit_code == 0, result.output
    target_s3_objects = mock_s3.list_objects_v2(Bucket=target_bucket)
    target_s3_objects["Contents"][0]["Key"] == report.target_key
    assert len(target_s3_objects["Contents"]) == 1


def test_files_get_uploaded_to_sonder_bucket(
    marriott_fdf_report_factory, mock_s3, tmp_path, moto_server
):
    bucket_name = "sonder_bucket"
    mock_s3.create_bucket(Bucket=bucket_name)

    report_date = date(2024, 12, 5)
    owner_id = "12345"
    feed_name = "revenue"
    report = marriott_fdf_report_factory(
        source_bucket_name=bucket_name,
        report_date=report_date,
        feed_name=feed_name,
        owner_id=owner_id,
    )

    file_path = tmp_path / f"{feed_name}_{report_date.strftime('%Y%m%d')}.csv"
    file_path.write_bytes(report.report_data.to_csv())

    target_uri = generate_target_uri(bucket_name, feed_name, report_date)

    sync_local_to_sonder_s3(
        temp_dir=tmp_path,
        target_uri=target_uri,
    )

    assert (
        mock_s3.get_object(
            Bucket=bucket_name,
            Key=report.target_key,
        )["Body"].read()
        == report.report_data.to_csv()
    )


def test_sync_s3_buckets_end_to_end(marriott_fdf_report_factory, mock_s3, tmp_path):
    source_bucket = "marriott_bucket_2"
    target_bucket = "sonder_bucket_2"
    mock_s3.create_bucket(Bucket=source_bucket)
    mock_s3.create_bucket(Bucket=target_bucket)

    new_reports = [
        marriott_fdf_report_factory(
            source_bucket_name=source_bucket,
            report_date=date(2024, 12, 5),
            feed_name="revenue",
            owner_id="12345",
        ),
        marriott_fdf_report_factory(
            source_bucket_name=source_bucket,
            report_date=date(2024, 12, 6),
            feed_name="revenue",
            owner_id="12345",
        ),
    ]

    existing_reports = [
        new_reports[0],
        marriott_fdf_report_factory(
            source_bucket_name=target_bucket,
            report_date=date(2024, 12, 4),
            feed_name="revenue",
            owner_id="12345",
        ),
    ]

    for report in new_reports:
        mock_s3.put_object(
            Bucket=source_bucket,
            Body=report.report_data.to_csv(),
            Key=report.source_key,
        )
    for report in existing_reports:
        mock_s3.put_object(
            Bucket=target_bucket,
            Body=report.report_data.to_csv(),
            Key=report.target_key,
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

    assert result.exit_code == 0, result.output
    target_s3_objects = mock_s3.list_objects_v2(Bucket=target_bucket)
    assert len(target_s3_objects["Contents"]) == 3
