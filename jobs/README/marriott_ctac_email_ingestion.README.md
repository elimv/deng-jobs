# Daily Commission Extract
This Airflow DAG processes daily commission reports received via email from Marriott, extracts the attached CSV file, and ingests the data into Snowflake for analytics and reporting purposes.

## How It Works
### Step 1: Email Reception (AWS account -> `sonder-data`)
- AWS SES receives emails sent to `ctac-ingestion-production@data.sndr.to` and automatically stores the raw email file in S3 bucket `sonder-datalake-production` under the key `bluesky-mcmt-ctac/raw-email`

### Step 2: Email Processing (task `move_ctac_report_from_email_to_s3`)
- Gets raw email file based on `last_modified_date` from `sonder-datalake-production/bluesky-mcmt-ctac/raw-email`
- Parses the raw email as a `email.Message` object and extracts the CSV attachment with filename `sonder_daily_commision_extract.csv`
- Extracted CSV file is stored at `sonder-datalake-production/marriott-supplementary/raw/sonder_daily_commision_extract/<date>/sonder_daily_commision_extract.csv`

### Step 3: Snowflake Ingestion (task `load_ctac_report_to_snowflake`)
- Reads the CSV from `sonder-datalake-production/marriott-supplementary/raw/sonder_daily_commision_extract/<date>/sonder_daily_commision_extract.csv`
- Validates the schema and rename the columns if needed
- Ingest the data into Snowflake table `BLUESKY.MARRIOTT_SUPPLEMENTARY.DAILY_COMMISION_EXTRACT`

## Report Details
| Attribute | Value |
| --------- | ----- |
| **Expected file name** | `sonder_daily_commision_extract.csv` |
| **Frequency** | Daily (early morning) |
| **Source** | Marriott automated system |
| **Email recipient** | `ctac-ingestion-production@data.sndr.to`, `ctac-ingestion-staging@data.sndr.to`, `ctac-ingestion-development@data.sndr.to` |
| **Data format** | CSV with header row |
| **Target Database** | `BLUESKY` |
| **Target Schema** | `MARRIOTT_SUPPLEMENTARY` |
| **Target Table** | `DAILY_COMMISION_EXTRACT` |
| **Retention** | Raw files retained in S3 for audit purposes |
| **Column renaming** | This job includes column renaming |
| **Contact** | `Claudia.Reiger@marriott.com` or `clay.jackson@sonder.com` |

## Potential Failure Points & Resolution
### 1. Missing Email or Report
**Symptoms:**
- `move_ctac_report_from_email_to_s3` rask fails

**Resolution:**
1. Check task logs and check raw email at `sonder-datalake-production/bluesky-mcmt-ctac/raw-email`
3. If the raw email is not present in the source bucket or the raw email exists but it does not include the report, contact Marriott's support team to investigate email delivery

### 2. Incorrect Report Schema
**Symptoms:**
- `load_ctac_report_to_snowflake` task fails
- Schema validation errors in logs
- Unexpected or missing columns in CSV
- Data type mismatches in Snowflake table `BLUESKY.MARRIOTT_SUPPLEMENTARY.DAILY_COMMISION_EXTRACT`

**Resolution:**
- If the error is related to unexpected/missing columns or data type mismatch, contact Marriott's support team to verify report schema
- Any other error, contact Data Platform team
