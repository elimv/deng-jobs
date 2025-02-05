import hashlib
import moto
import pandas as pd
from datetime import date, datetime, time

from python.bluesky.move_rna_from_email_s3 import move_rna_from_ses_s3


def test_move_new_email_with_one_attachment_from_ses_s3(
    mocker, mock_s3, cli_runner, rna_report_factory, monkeypatch, rna_report_to_email_converter
):
    source_bucket = "rna_sftp_bucket"
    monkeypatch.setenv("SOURCE_BUCKET", source_bucket)
    mock_s3.create_bucket(Bucket=source_bucket)
    source_prefix = "test"
    monkeypatch.setenv("SOURCE_PREFIX", source_prefix)

    destination_bucket = "sonder_datalake_bucket"
    mock_s3.create_bucket(Bucket=destination_bucket)
    monkeypatch.setenv("DESTINATION_BUCKET", destination_bucket)

    rna_report = rna_report_factory(report_name="reservations", report_date=date(2024, 12, 7))

    email_object = rna_report_to_email_converter(rna_report)

    email_key = f"{source_prefix}/{hashlib.sha256(email_object.as_bytes()).hexdigest()}"
    mock_s3.put_object(Bucket=source_bucket, Body=email_object.as_bytes(), Key=email_key)

    key = (
        moto.s3.models.s3_backends["123456789012"]["global"].buckets[source_bucket].keys[email_key]
    )
    key.last_modified = datetime.combine(rna_report.date, datetime.min.time())

    result = cli_runner.invoke(
        move_rna_from_ses_s3,
        [
            "--report-name",
            rna_report.name,
            "--report-date",
            rna_report.date.strftime("%Y-%m-%d"),
        ],
    )
    assert result.exit_code == 0
    reports_in_destination = mock_s3.list_objects_v2(Bucket=destination_bucket)["Contents"]
    assert len(reports_in_destination) == 1
    s3_report_bytes = mock_s3.get_object(
        Bucket=destination_bucket, Key=reports_in_destination[0]["Key"]
    )["Body"].read()

    s3_report_dataframe = pd.read_excel(s3_report_bytes)

    assert s3_report_dataframe.equals(rna_report.report_data.as_dataframe)


def test_move_rna_from_email_gets_latest_email_for_given_date(
    mock_s3, cli_runner, rna_report_factory, monkeypatch, rna_report_to_email_converter
):
    source_bucket = "rna_sftp_bucket"
    monkeypatch.setenv("SOURCE_BUCKET", source_bucket)
    mock_s3.create_bucket(Bucket=source_bucket)
    source_prefix = "test"
    monkeypatch.setenv("SOURCE_PREFIX", source_prefix)

    destination_bucket = "sonder_datalake_bucket"
    mock_s3.create_bucket(Bucket=destination_bucket)
    monkeypatch.setenv("DESTINATION_BUCKET", destination_bucket)

    report_name = "reservations"
    report_date = date(2024, 12, 7)

    rna_reports = []
    for i in range(5):
        rna_report = rna_report_factory(report_name=report_name, report_date=report_date)
        rna_report.report_data.add_row(["2024-12-07", 100 * i, 9 * i])
        rna_reports.append(rna_report)

    email_objects = []
    for report in rna_reports:
        email_objects.append(rna_report_to_email_converter(report))

    for object_num, email_object in enumerate(email_objects):
        email_key = f"{source_prefix}/{hashlib.sha256(email_object.as_bytes()).hexdigest()}"
        mock_s3.put_object(Bucket=source_bucket, Body=email_object.as_bytes(), Key=email_key)
        key = (
            moto.s3.models.s3_backends["123456789012"]["global"]
            .buckets[source_bucket]
            .keys[email_key]
        )
        # Increment the time by 1 second to ensure the latest email is picked up
        key.last_modified = datetime.combine(report_date, time(minute=object_num))

        result = cli_runner.invoke(
            move_rna_from_ses_s3,
            [
                "--report-name",
                report_name.upper(),  # Ensure case insensitivity
                "--report-date",
                report_date.strftime("%Y-%m-%d"),
            ],
        )
    assert result.exit_code == 0
    reports_in_destination = mock_s3.list_objects_v2(Bucket=destination_bucket)["Contents"]
    assert len(reports_in_destination) == 1
    s3_report_bytes = mock_s3.get_object(
        Bucket=destination_bucket, Key=reports_in_destination[0]["Key"]
    )["Body"].read()

    s3_report_dataframe = pd.read_excel(s3_report_bytes)

    assert s3_report_dataframe.equals(rna_reports[-1].report_data.as_dataframe)
