# Bluesky Data Pipeline

This directory contains scripts for syncing and processing data between different S3 buckets and Snowflake for the Bluesky Project.

## Commands

### `sync_s3_buckets.py`

Syncs files from Marriott's S3 to Sonder's S3 via local filesystem. Requires Marriott S3 credentials in AWS Secrets Manager.

**Required Environment Variables:**
- `MARRIOTT_ACCESS_TOKEN_SECRET_NAME`: Points to AWS Secret Manager secret containing Marriott credentials

```shell
python sync_s3_buckets.py \
    --feed-name FEED_NAME \
    --report-date YYYY-MM-DD \
    --owner-id OWNER_ID \
    --source-bucket MARRIOTT_BUCKET \
    --target-bucket SONDER_BUCKET
```

* Note that the `feed-name` is case sensitive

### `move_rna_from_s3_sftp.py`

Moves RNA reports from SFTP S3 bucket to data lake S3.

```shell
python move_rna_from_s3_sftp.py --report-file-name REPORT_NAME
```

**Required Environment Variables:**
- `SOURCE_BUCKET`
- `SOURCE_PREFIX`
- `DESTINATION_BUCKET`

### `move_report_from_ses_s3.py`

Extracts report attachments from emails in SES S3 bucket and moves them to data lake S3.

```shell
python move_report_from_ses_s3.py \
    --report-name REPORT_NAME \
    --report-date YYYY-MM-DD
```

**Required Environment Variables:**
- `SOURCE_BUCKET`
- `SOURCE_PREFIX`
- `DESTINATION_BUCKET`

**Supported Formats:** `.csv`, `.xlsx`

### `ingest_to_snowflake.py`

Loads data from S3 into Snowflake staging tables and merges into target tables.

```shell
python ingest_to_snowflake.py \
    --report-name REPORT_NAME \
    --report-type <oracle_rna|marriott_fdf|marriott_supplementary> \
    --report-date YYYY-MM-DD \
    --environment <development|staging|production>
```

**Required Environment Variables:**
- `SNOWFLAKE_USER`
- `SNOWFLAKE_PASSWORD`
- `SNOWFLAKE_WAREHOUSE`
- `SNOWFLAKE_ACCOUNT`
- `SNOWFLAKE_ROLE`

## Error Handling

All scripts include comprehensive error handling and logging:
- Failed operations are logged with detailed error messages
- Scripts exit with non-zero status codes on failure
- S3 files are tagged with success/failure status

## Project Structure

```
bluesky/
├── models/              # Data models and configurations
├── schemas/            # Report schema definitions
│   ├── marriott_fdf/
│   |── oracle_rna/
|   └── marriott_supplementary/
├── tagging/            # S3 tagging utilities
├── utils/              # Shared utility functions
├── validation/         # Data validation logic
├── errors.py          # Custom exception definitions
├── ingest_to_snowflake.py
├── move_report_from_email_s3.py
├── move_rna_from_s3_sftp.py
└── sync_s3_buckets.py
```