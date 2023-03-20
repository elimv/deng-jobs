### Deng job clean up details
This file contains the details around jobs that were no longer necessary and hence removed from the code.
The following jobs have been confirmed by the data eng team that these are no longer being used.

| Job name        | Date of deleteion           | Last commit hash  |
| ------------- |:-------------:| -----:|
| demand360_pipeline_upload_sftp     | March 16th 2023 | 3fa5f07e3b399ad187c2bc0d43b644b428af57f4 |
| demand360_create_summary_views     | March 16th 2023 | 3fa5f07e3b399ad187c2bc0d43b644b428af57f4 |
| demand360_ingestion | March 16th 2023 | 3fa5f07e3b399ad187c2bc0d43b644b428af57f4 |
| deloitte_audit_data_ingestion     | March 16th 2023 | 3fa5f07e3b399ad187c2bc0d43b644b428af57f4 |
| pipedrive_to_salesforce     | March 16th 2023 | 3fa5f07e3b399ad187c2bc0d43b644b428af57f4 |
| pipedrive_file_attachments_to_salesforce | March 16th 2023 | 3fa5f07e3b399ad187c2bc0d43b644b428af57f4 |
| pipedrive_deals_change_log_job     | March 16th 2023 | 3fa5f07e3b399ad187c2bc0d43b644b428af57f4 |
| sync_summa_events_to_s3_datalake     | March 16th 2023 | 3fa5f07e3b399ad187c2bc0d43b644b428af57f4 |
| smith_travel_research_census_data_loader | March 16th 2023 | 3fa5f07e3b399ad187c2bc0d43b644b428af57f4 |
| onboard-data-ingestion     | March 16th 2023 | 3fa5f07e3b399ad187c2bc0d43b644b428af57f4 |


### Note:
The following jobs have been turned off in production for more than 3+ months (as of March 16, 2023):
1. daily_files_s3_monitoring
2. ota_reviews
3. revenue_dashboards
4. sync_kupon_events_to_s3_datalake
5. trustyou_reviews
6. listing_uptime_sf
7. import_check
