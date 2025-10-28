# DAG Documentation: [DAG_NAME]

## 1. Overview
**Description**: [Brief description of what this pipeline does and its business purpose]

**Owner Team**: [Team name responsible for this DAG - default option: Data team]

## 2. Schedule & Timing
**Schedule Interval**: [Cron expression or preset, e.g., `0 8 * * *` (daily at 8 AM UTC)]

**SLA**: [Time by which DAG should complete, if applicable]

**Data Freshness Window**: [How recent is the data being processed - 1 day lag, real-time, etc.]

## 3. Data Source Information
**Source Type**: [File/API/Database/Stream]

**File Arrival Time**: [If applicable - when files typically arrive, e.g., "Daily at 6:00 AM UTC"]

**Source Location**: [S3 path, API endpoint, database table, etc.]

**Data Time Range**: [What period each run covers - Daily/Weekly/Monthly/Full Snapshot]

**Expected Data Volume**: [Typical row count or file size]

## 4. Target Information
**Target Database**: [database_name]

**Target Schema**: [schema_name]

**Target Table(s)**:
- `[table_name_1]` - [brief description]
- `[table_name_2]` - [brief description]

**Load Type**: [Full Refresh / Incremental / Merge]

## 5. Dependencies & Impact

### Upstream Dependencies
- [List any DAGs, external processes, or systems this DAG depends on]

### Downstream Dependencies
**Critical**: [Yes/No - Can this wait until next run?]

**Impacted Processes**:
- [Process/DAG name] - [Impact description]
- [Dashboard/Report name] - [Used by which team]

**Business Impact if Delayed**: [Describe what happens if this data is late]

## 6. Contacts & Escalation

### Primary Contacts
**Data Engineering Owner**: [Name] - [Email/Slack handle]

**Source System POC**: [Name] - [Email/Slack handle] - [Timezone]

**Business Stakeholder**: [Name] - [Email/Slack handle] - [Department]

### Escalation Path
1. [First level - e.g., Try automated retry]
2. [Second level - e.g., Contact Data Eng owner]
3. [Third level - e.g., Contact source system team if source issue]
4. [Fourth level - e.g., Notify stakeholders if SLA at risk]

## 7. Debugging & Root Cause Analysis

### Where to Look for Errors
1. **Task Logs**: Check the failed task's logs in Airflow UI
   - Navigate to DAG → Graph View → Click failed task (red) → Logs
   - Look for ERROR, EXCEPTION, or FAILED messages

2. **Common Error Patterns**:

   **File Validation Errors**:
   - `File extension '{ext}' is not allowed` - InvalidFileExtensionError: Unsupported file type
   - `File has headers but no data rows` - EmptyFileError: Empty file or missing data
   - `File headers do not match expected schema` - HeaderMismatchError: Missing/unexpected columns
   - `CSV format validation failed` / `Row {n}: expected {x} columns but found {y}` - CsvFormatError: Inconsistent column counts
   - `Failed to decode file as UTF-8` - UnicodeDecodeError: File encoding issues
   - `Multiple validation errors occurred` - CompositeValidationError: Multiple validation failures

   **AWS S3 Errors**:
   - `AccessDenied` - Permission denied for S3 operations
   - `NoSuchKey` - S3 object doesn't exist

   **Data Processing Errors**:
   - `Data type conversion failed` - ValueError: Unable to convert data types
   - `Failed to convert column to datetime` - ValueError: Invalid date format
   - `Failed to read Excel file` - ValueError: Excel file reading failures
   - `Unsupported file extension` - ValueError: File type not supported

   **Data Availability Errors**:
   - `Report '{name}' for {date} not found in S3` - IngestionException: Report missing
   - `No new reports found` - NoNewReportsError: No data to process
   - `No emails found for {date}` - NoEmailsForReportDate: Email source missing
   - `No files found in source uri` - NoFilesInMarriottBucket: Empty source location

   **Kubernetes Pod Errors**:
   - `OOMKilled` / Pod status `Error` / Exit code 137 - Out of memory: Pod exceeded memory limits
   - Pod keeps restarting - Insufficient resources or memory leak in data processing


3. **Key Information to Extract**:
   - Exact error message and stack trace
   - Timestamp when error occurred

## 8. Additional Notes

**Known Issues**:
- [Any recurring issues or quirks to be aware of]

**Related Documentation**:
- [Link to source system docs]
- [Link to business requirements]
- [Link to data dictionary]

**Validations Docs**:
- [BlueSky Pre-Ingestion File Validations](https://github.com/Flatbook/deng-jobs/blob/main/python/bluesky/VALIDATIONS.md) - Comprehensive documentation of all file validation checks performed before ingestion
