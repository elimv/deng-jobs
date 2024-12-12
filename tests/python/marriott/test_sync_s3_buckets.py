from python.marriott.sync_s3_buckets import generate_source_prefix, sync_marriott_s3_to_local


def test_files_get_downloaded_from_marriott_bucket(
    report_factory, mock_s3, tmp_path, moto_server, test_env
):
    bucket_name = "marriott_bucket"
    mock_s3.create_bucket(Bucket=bucket_name)

    date = "20241205"
    owner_id = "12345"
    feed_name = "revenue"
    report = report_factory(
        bucket_name=bucket_name,
        date=date,
        feed_name=feed_name,
        owner_id=owner_id,
    )

    source_prefix = generate_source_prefix(bucket_name, owner_id, feed_name, date)
    source_uri = f"s3://{source_prefix}"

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
    breakpoint()
