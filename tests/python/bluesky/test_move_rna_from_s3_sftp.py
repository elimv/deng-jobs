import moto
from click.testing import CliRunner
from datetime import date, datetime

from python.bluesky.move_rna_from_s3_sftp import move_rna_from_s3_sftp


def test_move_rna_from_s3_sftp_end_to_end(mock_s3, tmp_path, rna_report_factory, monkeypatch):

    source_bucket = "rna_sftp_bucket"
    monkeypatch.setenv("SOURCE_BUCKET", source_bucket)
    mock_s3.create_bucket(Bucket=source_bucket)

    source_prefix = "test"
    monkeypatch.setenv("SOURCE_PREFIX", source_prefix)

    destination_bucket = "sonder_rna_bucket"
    mock_s3.create_bucket(Bucket=destination_bucket)
    monkeypatch.setenv("DESTINATION_BUCKET", destination_bucket)

    existing_reports = [
        rna_report_factory(report_name="reservations", report_date=date(2024, 12, 5)),
        rna_report_factory(report_name="reservations", report_date=date(2024, 12, 6)),
    ]

    for report in existing_reports:
        mock_s3.put_object(
            Bucket=destination_bucket, Body=report["report_csv_body"], Key=report["target_key"]
        )

    sftp_reports = [
        rna_report_factory(report_name="reservations", report_date=date(2024, 12, 7)),
    ]

    for report in sftp_reports:
        mock_s3.put_object(
            Bucket=source_bucket, Body=report["report_csv_body"], Key=report["source_key"]
        )
        key = (
            moto.s3.models.s3_backends["123456789012"]["global"]
            .buckets[source_bucket]
            .keys[report["source_key"]]
        )
        key.last_modified = datetime.combine(report["report_date"], datetime.min.time())

    runner = CliRunner()
    result = runner.invoke(
        move_rna_from_s3_sftp,
        [
            "--report-file-name",
            "reservations.csv",
        ],
    )
    total_reports_in_destination = mock_s3.list_objects_v2(Bucket=destination_bucket)
    assert len(total_reports_in_destination["Contents"]) == 3
    assert result.exit_code == 0
