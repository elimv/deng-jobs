# revenue_management_fplos_settings_export

## Description
This job saves the entire contents of rm_platform.rm_platform.fplos_settings to an S3 bucket: revenue-management as a CSV file

## Source 
  * `rm_platform.rm_platform.fplos_settings`

  
## Target
Data are loaded into an S3 Bucket:
* `revenue-management`

## Idempotency
This job can be safely re-run as it will create another file with a UUID

## SLA times
The job is scheduled to run once per day, and the results are not urgently required.

## Dependencies
This job does not have any dependencies

## Links
* Asana Request: https://app.asana.com/0/0/1200784404227003/f
