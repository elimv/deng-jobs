# iata_tmc_mapping_ingestion


## Description
This job loads the IATA codes for the following Travel management companies (TMC).
1. ABC
2. BCD
3. Hickory
4. Internova
5. Flight Centre
6. CTM
7. Radius
8. Direct travel


The IATA TMC mapping data will be used to generate IATA Monthly Reports.
Asana Task: https://app.asana.com/0/1192059891141631/1206206906401334


The job will be triggered manually as there is no set cadence when we receive the files or if we receive the file prior to generating the Monthly report.
The excel files need to be loaded to S3 bucket sonder-tmc-details in sonder-data account prior to starting the job. The excel files need to be renamed in a standard format as following:
1. ABC (ABC Global Services IATA List.Xslx)
2. BCD (BCDGlobalIATAListforSonder.Xslx)
3. Hickory (HICKORY HOTEL IATA FILE.xlsx)
4. Internova (Agency List for Providers.xlsx)
5. Flight Centre (IATA Masterlist Flight centre.xlsx)
6. CTM (IATA GENERAL_CTM.xlsx)
7. Radius (IATA GENERAL_Radius.xlsx)
8. Direct travel (Direct Travel ARC ATA list.xlsx)


Note: Update the column name in Hickory file from
1. "PARTNER Agency Name-
INTERNAL ONLY DO NOT DISTRIBUTE" to PARTNER Agency Name before loading it in S3.

2. CTM and Radius are same company with different IATA information. Create a copy CTM and radius excel sheet and rename on of the sheet as IATA GENERAL_CTM.xlsx and other one as IATA GENERAL_Radius.xlsx. This is done as we cannot load 2 tabs from the same sheet.



## Source
Excel files will be loaded into the S3 bucket sonder-tmc-details in sonder-data account.
TMC email the IATA code data to Emily Hampson once a month at different cadence. Sam chuna or the data eng team will load the files in the S3 bucket for the data ingestion.


# Target
The data flows through the ingestion framework and a copy of the data is saved in the prefix
"working" of sonder-datalake-production bucket in S3. After it's ingested into the snowflake db, the
data is moved to the prefix "archive"


The data stored in the `DWH.TMC_DETAILS.<TMC_NAME>`.


After ingestion, the IATA codes with the tmc name is loaded into `DWH.TMC_DETAILS.TMC_IATA_MAPPING`




## Job Failure
In the event of failure, we need to check if the file exists in the sonder-tmc-details S3 bucket.
If yes, the job can be re-run safely.


## Contacts


- Emily Hampson (emily.hampson@sonder.com)
- Sam Chuna (sam.chuna@sonder.com)
