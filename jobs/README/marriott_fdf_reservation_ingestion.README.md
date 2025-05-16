## Report Content

### Report Description
The Reservations data extract provides the latest picture of reservations data based on the night-of-stay level. It contains historical information for individual hotels, providing market prefix, market segment, and rate program level data for specified dates.

### File Name
`Reservation_YYYYMMDD.csv` where YYYYMMDD is the year-month-day the file is created (e.g., 20250127 for January 27, 2025).

### Frequency
Daily extract.

### File Layout
- **Header**: Contains column headers matching the data dictionary
- **Column Delimiter**: Comma (,)
- **Values**: Each column and value is enclosed with double quotes ("")
- **Null Handling**: Empty space for null values
- **Line Character**: \n (UNIX representation)

### Filters Applied
- Property status is Open
- Ignore property which is marked (De-flag date defined) for closure
- Stay Date between current date minus 14 days and current date plus 365 days
- Current Reservation only (Stayed Paid, In House, On the Books) and does not include Cancelled or No-Show reservations

### Important Notes
- When the extract gets generated on a particular day, the reservations created or modified on that day minus (-) 2 days data will have full enrichments (currency conversion, channel details etc.)
- Extract day minus (-) 1 day reservations data until 12 pm ET will be included in the extract but will not have data enrichments like currency conversion, channel details, etc. applied to it

## Schedule
Daily at 6:00 am ET.

## Retention
Files are retained for 14 days. After this period, the file will be deleted from the MI external S3 bucket.

## Processing Issues
If for some reason the daily data is not received or processed for this Reservation feed, it will be caught up in the next run.

## Contact
If you encounter any issues, contact:
- datafeed.support@marriott.com