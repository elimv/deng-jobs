# revenue_management_fplos_settings_export

## Description
This job saves the entire contents of rm_platform.rm_platform.fplos_settings from Snowflake to an S3 bucket: revenue-management as a CSV file.
FPLOS: Full Pattern Length of Stay. 
The values in this export will be used by the pricing and distribution engineering team to drive the prices of units based on the occupancy dates.

## Source 
Export the contents of a Snowflake table:
  * `rm_platform.rm_platform.fplos_settings`
  
## Target
Data are loaded into an S3 Bucket:
* `revenue-management`
Prefix:
* `revenue-management/working/fplos_settings`

## Idempotency
This job can be safely re-run as it will create another file with a UUID

## SLA times
The job is scheduled to run once per day, and the results are not urgently required.

## Dependencies
This job does not have any dependencies.

## Links
* Asana Request: https://app.asana.com/0/0/1200784404227003/f
