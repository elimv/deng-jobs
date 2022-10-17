# Airdna Data Ingestion
## End-to-end test CLI
We can now run test airdna data ingestion in our local environment as we move away from the cluster
environment provided through Databricks. The purpose of the local end-to-end testing is to make
sure the ingested data maintains integrity and is consistent with the raw data. This is not the same
as unit testing before pushing code to remote branch.

The actual code that performs the ingestion is executed on an EMR cluster in the sonder-prod-data
account. The cluster configuration is defined in the cluster_config.json file. Depending on the 
nature of data, the python files that execute on the EMR cluster is daily_calendars_import.py, 
daily_properties_import.py, monthly_exended_properties_import.py and monthly_performance_import.py.
Note that EMR gets these files from the following 
S3 location: S3://deng-jobs/scripts/venv/{branch}/ (Not from the container on airflow). You could 
either manually upload the files to that S3 key during testing, or commit your changes and push to the
tracking remote branch. CI/CD will automatically upload those files to the correct S3 location for you. 


The script first generates testing environment such as test tables and
upload csv files to s3 in development bucket and then create an EMR job flow to execute the above
mentioned pyscript corresponding to the nature of data. 

There are also data validations setup to check end result data in each test tables
to make sure data are generated and written correctly into snowflake.

### Setup local environment to run end-to-end test
In your shell, run following command to setup environment variables.
```
export AIRDNA_TEST_SNOWFLAKE_USER='youremailaddress'
```

**NOTE: you need to request for your personal snowflake account to have access
to role `airdna_test_environment_creator` and `airdna_test_runner`
### How to run test airdna cli
```
AWS_PROFILE=sonder-prod-data PYTHONPATH=. python python/data_acquisition/airdna/test_airdna_command.py <job_name> <branch> 
```
job_name can be [daily_calendar | daily_property | monthly_extended | monthly_performance]. branch 
should correspond to our current branch you are on so you are guaranteed to run the matching file. 

The emr cluster that executes the job can be found here: 
https://us-east-1.console.aws.amazon.com/elasticmapreduce/home?region=us-east-1#cluster-list, look for cluster name
that starts with "airdna"


