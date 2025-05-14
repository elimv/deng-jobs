## Report Content

### Report Description
The One Yield (OY) data extract provides the latest picture of daily projections. It contains on the books information for the group, contract and transient segments, as well as forecasted information for hotels using Peoplesoft.

### File Name
`OY_Daily_Revenue_Planning_YYYYMMDD.csv` where YYYYMMDD is the year-month-day the file is created (e.g., 20210727 for July 27, 2021).

### Frequency
Daily extract.

### File Layout
- **Header**: Contains column headers matching the data dictionary
- **Column Delimiter**: Comma (,)
- **Values**: Each column and value is enclosed with double quotes ("")
- **Null Handling**: Empty space for null values
- **Line Character**: \n (UNIX representation)

### Filters Applied
- Property status is Open and not closed date defined
- WHERE STAYDATE BETWEEN current_date() AND current_date() + 365 and date(D_RUN i.e. as-of-date) is current_date() - 1
- Candidate Keys is a combination of Masha_CD, Timestamp and INV_DATE

### Important Notes
When the extract gets generated on a particular day, the OY daily data created or modified will extract OY Daily projections data as of extract day minus(-) 1.

## Schedule
Daily at 11:00 AM EST.

## Retention
Files are retained for 14 days. After this period, they will be deleted from the MI external S3 bucket.

## Processing Issues
If the extract is not received or processed on any day, it will be caught up in the next successful run under separate date folders with respective extracts even for missing days.

For example, if the process failed to create an extract on August 1, 2022, then during a successful run on August 2, 2022, the Marriott External Bucket will have two folders with respective extracts:
- dt=20220801 (for the missing day)
- dt=20220802 (current day)

## Contact
If you encounter any issues, contact:
- datafeed.support@marriott.com