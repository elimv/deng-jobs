# Airdna Data Ingestion
## End-to-end test CLI
We can now run test airdna data ingestion in our local environment
as databricks' code is moved into deng-job repo.

The script will first generate testing environment such as test tables and
upload csv files to s3 in development bucket and then send code to databricks.
The reason that it is decided to actually send code to databricks because
in `dengbase` databricks API every time we submit code to databricks,
databricks will create new cluster to run submitted code and new cluster need to
have required python packages installed to run airDNA data ingestion.
So by actually running code in databricks, it can tell us if any libraries are missing.
Moreover, there are pyspark functions that we want to make sure they are running without
issue with test csv files and test tables.

There are also data validations setup to check end result data in each test tables
to make sure data are generated and written correctly into snowflake.

### Setup local environment to run end-to-end test
In your shell, run following command to setup environment variables.
```
export SNOWFLAKE_USER=airflow-etl
export SNOWFLAKE_PASSWORD='snowflake-password'
export DATABRICKS_TOKEN='databrick token'
export AIRDNA_TEST_SNOWFLAKE_USER='youremailaddress'
```
For databrick's token if you don't have it, please contact Joe or Por
**NOTE: you need to request for your personal snowflake account to have access
to role `airdna_test_environment_creator` and `airdna_test_runner`
### How to run test airdna cli
```
AWS_PROFILE=sonder-master PYTHONPATH=. python python/data_acquisition/airdna/test_airdna_command.py job_name
job_name can be [monthly_extended_test | monthly_performance_test | daily_property_test | daily_calendar_test]
```
***Note: If you only have one aws profile in your config file under ~/.aws/confg you don't need to
add AWS_PROFILE=sonder-master

