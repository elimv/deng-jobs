## Report Content

### Report Description
The Medallia Guest Satisfaction Survey (GSS) metrics data extract contains counts of 9-10 and total survey responses for the core-6 GSS questions:
- ITR (Intent to Recommend)
- Elite Appreciation
- Cleanliness
- Staff Service
- Food & Beverage
- Maintenance & Upkeep

### File Name
`GSS_Metrics_YYYYMMDD.csv` where YYYYMMDD is the date the file was generated.

### Frequency
Daily extract containing data from the past rolling 90 days.

### File Layout
- **Header**: Contains column headers matching the data dictionary
- **Column Delimiter**: Comma (,)
- **Values**: Each column and value is enclosed with double quotes ("")
- **Null Handling**: Empty space for null values
- **Line Character**: \n (UNIX representation)

### Important Notes
- All records are separated by MARSHA code and core-6 GSS question
- Data is processed and updated daily based on Marriott's internal processing timelines
- TOTAL_9_10_RESPONSES is the count of 9's and 10's for all responses for that property for that question on that day
- TOTAL_1_10_RESPONSES is the count of responses that answered the question for that property for that question on that day
- To determine the GSS score for a specific question, use the following equation: (TOTAL_9_10_RESPONSES / TOTAL_1_10_RESPONSES) * 100

## Schedule
Daily at 6:00 AM EST / Jobs start after successful completion of the process that loads the Medallia GSS data into Snowflake.

## Retention
Files are retained until the next day's file is uploaded. After this period, the previous day's file will be removed from the MI external S3 bucket.

## Processing Issues
If data is not received or processed on any day, it will be caught up in the next run.

### Recovering from Data Quality Issues
Each extract file contains an "Extract_Create_Date" field as well as 90 days of rolling records. If there is a processing delay or a data correction, the latest file delivered can be used to update/replace files in the Franchisee systems.

## Contact
If you encounter any issues, contact:
- datafeed.support@marriott.com