import hashlib
import moto
import pandas as pd
from datetime import date, datetime, time

from python.bluesky.move_report_from_email_s3 import move_report_from_ses_s3


def test_move_new_email_with_one_attachment_from_ses_s3(
    mocker,
    mock_s3,
    cli_runner,
    marriott_supplementary_report_factory_not_encrypted,
    monkeypatch,
    marriott_supplementary_report_to_email_converter,
):
    source_bucket = "supplementary_ses_bucket"
    monkeypatch.setenv("SOURCE_BUCKET", source_bucket)
    mock_s3.create_bucket(Bucket=source_bucket)
    source_prefix = "test"
    monkeypatch.setenv("SOURCE_PREFIX", source_prefix)

    destination_bucket = "sonder_datalake_bucket"
    mock_s3.create_bucket(Bucket=destination_bucket)
    monkeypatch.setenv("DESTINATION_BUCKET", destination_bucket)

    report = marriott_supplementary_report_factory_not_encrypted(
        source_bucket_name="marriott",
        report_date=date(2024, 12, 5),
        feed_name="test",
        owner_id="12345",
    )

    email_object = marriott_supplementary_report_to_email_converter(report)

    email_key = f"{source_prefix}/{hashlib.sha256(email_object.as_bytes()).hexdigest()}"
    mock_s3.put_object(Bucket=source_bucket, Body=email_object.as_bytes(), Key=email_key)

    key = (
        moto.s3.models.s3_backends["123456789012"]["global"].buckets[source_bucket].keys[email_key]
    )
    key.last_modified = datetime.combine(report.date, datetime.min.time())

    result = cli_runner.invoke(
        move_report_from_ses_s3,
        [
            "--report-name",
            report.name,
            "--report-date",
            report.date.strftime("%Y-%m-%d"),
        ],
    )
    assert result.exit_code == 0
    reports_in_destination = mock_s3.list_objects_v2(Bucket=destination_bucket)["Contents"]
    assert len(reports_in_destination) == 1
    s3_report_bytes = mock_s3.get_object(
        Bucket=destination_bucket, Key=reports_in_destination[0]["Key"]
    )["Body"].read()

    s3_report_dataframe = pd.read_excel(s3_report_bytes)

    assert s3_report_dataframe.equals(report.report_data.as_dataframe)


def test_move_report_from_ses_s3_gets_latest_email_for_given_date(
    mock_s3,
    cli_runner,
    marriott_supplementary_report_factory_not_encrypted,
    monkeypatch,
    marriott_supplementary_report_to_email_converter,
):
    source_bucket = "supplementary_ses_bucket"
    monkeypatch.setenv("SOURCE_BUCKET", source_bucket)
    mock_s3.create_bucket(Bucket=source_bucket)
    source_prefix = "test"
    monkeypatch.setenv("SOURCE_PREFIX", source_prefix)

    destination_bucket = "sonder_datalake_bucket"
    mock_s3.create_bucket(Bucket=destination_bucket)
    monkeypatch.setenv("DESTINATION_BUCKET", destination_bucket)

    report_name = "test"
    report_date = date(2024, 12, 7)

    reports = []
    for i in range(5):
        report = marriott_supplementary_report_factory_not_encrypted(
            source_bucket_name="marriott",
            report_date=report_date,
            feed_name="test",
            owner_id="12345",
        )
        report.report_data.add_row(["2024-12-07", 100 * i, 9 * i])
        reports.append(report)

    email_objects = []
    for report in reports:
        email_objects.append(marriott_supplementary_report_to_email_converter(report))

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
            move_report_from_ses_s3,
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

    assert s3_report_dataframe.equals(reports[-1].report_data.as_dataframe)
