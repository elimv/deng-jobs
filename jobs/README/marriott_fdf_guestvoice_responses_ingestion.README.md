## Report Content
### Report Description
The Medallia Guest Satisfaction Survey (GSS) data extract contains raw responses for the core-6 GSS questions at the survey response level data granularity:
- ITR (Intent to Recommend)
- Elite Appreciation
- Cleanliness
- Staff Service
- Food & Beverage
- Maintenance & Upkeep

### File Name
`GSS_Responses_YYYYMMDD.csv` where YYYYMMDD is the date the file was generated.

### Frequency
Daily extract containing data from the past rolling 90 days.

### File Layout
- **Header**: Contains column headers matching the data dictionary
- **Column Delimiter**: Comma (,)
- **Values**: Each column and value is enclosed with double quotes ("")
- **Null Handling**: Empty space for null values
- **Line Character**: \n (UNIX representation)

### Important Notes
- Data processed and updated daily based on Marriott's internal processing timelines
- All records are separated by Survey ID and Booking ID
- One Survey ID may have multiple room numbers associated with it if the booking had reserved multiple rooms
- Some fields may be NULL if a response was not provided since they're not required:
  - Reason for Trip
  - Room Number
  - Room Type
  - Elite Appreciation Score
  - Cleanliness Score
  - Staff/Service Score
  - Food and Beverage Score
  - Maintenance/Upkeep Score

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