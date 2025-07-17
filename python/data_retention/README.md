# PII Redaction ScrubberScript
This project implements a ScrubberScript for redacting Personally Identifiable Information (PII) in response to user deletion requests. Instead of completely removing data, the script redacts sensitive information while maintaining database integrity.

The ScrubberScript processes deletion requests sent by the Bluesky Middleware in response to user deletion requests. A deletion request contains the tags needed to identify a user uniquely in Snowflake (depending on the target table which tags/keys are needed). The script gets all tables that contain PII data from target yaml files, and replaces the sensitive information with redacted values.

## How It Works
### Key Components
1. **Target YAML Files** -- Each system has a configuration file (`<system_name>.yaml`) that defines:
   - System name
   - Database/schema/table details per environment
   - Key columns used for record identification (must be present in deletion request tags)
   - PII columns that need redaction with their data types

2. **Deletion Requests (`deletion_requests`)** -- Tracked in the Snowflake table `data_platform_<environment>.pii.deletion_requests` that contains:
   - `id` - Unique request identifier
   - `tags` - JSON object with identifiers like email, user_id
   - `created_at_utc` - Request creation timestamp
   - `status` - Current status ('requested', 'completed', 'error')
   - `status_dt_utc` - Status update timestamp

3. **Deletion Results (`deletion_results`)** -- Records the outcome of each redaction operation in the Snowflake table `data_platform_<environment>.pii.deletion_results`:
   - `id` - Unique result identifier
   - `request_id` - Reference to the deletion request
   - `table_name` - Fully qualified name of the target table
   - `key_columns` - Array of column names used to identify records
   - `pii_columns` - Array of column names that were redacted
   - `row_affected` - Number of rows affected
   - `status` - Result status ('success', 'pending', 'error')
   - `errors` - Error message (if applicable)
   - `created_at_utc` - Creation timestamp

4. **Source Configuration** -- `source_config.yaml` file that defines helper tables to track requests and results:
   - Database names for each environment
   - Schema name
   - Table structures for `deletion_requests` and `deletion_results`

### Workflow
1. The ScrubberScript reads deletion requests with "requested" status from Snowflake by default (also includes options to reprocess deletion requests with status 'error' or 'completed' if needed)
2. For each request, it:
   - Loads the target configuration files to identify target tables with PII
   - Validates that all required key columns are present in the deletion request tags
   - Generates and executes `SQL UPDATE` statements to redact PII columns
   - Records the results of each operation as `target_deletion` (representing the task of deleting a target in Snowflake based on a deletion request, which maps to the deletion_result table)
   - Updates the request status to "completed" if all `target_deletion` operations run successfully or "error" if at least one `target_deletion` fails

### PII Redaction Mapping
The ScrubberScript replaces sensitive data with standardized placeholder values:
- Email addresses → `redacted@example.com`
- Phone numbers → `000-000-0000`
- Addresses → `1 Redacted Street, Redacted City, CA 90210, US`
- Timestamps → `1970-01-01 00:00:00`
- Dates → `1970-01-01`
- Other fields → `REDACTED`

## Configuration
### Target YAML Example

```yaml
system_name: example_system
production:
  database: DATA_PLATFORM_PRODUCTION
  schema: customer_data
  tables:
    - table_name: users
      key_columns:
        - email
      pii_columns:
        - column_name: email
          data_type: string
        - column_name: first_name
          data_type: string
        - column_name: last_name
          data_type: string
        - column_name: phone
          data_type: string
```

### Source YAML Example

```yaml
database:
  development: DATA_PLATFORM_DEVELOPMENT
  staging: DATA_PLATFORM_STAGING
  production: DATA_PLATFORM_PRODUCTION
schema: pii
tables:
  deletion_requests:
    table_name: deletion_requests
    columns:
      - id
      - tags
      - created_at_utc
      - status
      - status_dt_utc
  deletion_results:
    table_name: deletion_results 
    columns:
      - id
      - request_id
      - table_name
      - key_columns
      - pii_columns
      - row_affected
      - status
      - errors
      - created_at_utc
```

## Environment Variables
The following environment variables are required:
- `AIRFLOW_SNOWFLAKE_ACCTADMIN_USER` - Snowflake username
- `AIRFLOW_SNOWFLAKE_ACCTADMIN_PW` - Snowflake password